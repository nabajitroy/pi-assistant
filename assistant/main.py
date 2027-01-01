"""Starts the assistant.

Run from the project folder:
  python3 -m assistant.main               you type, it prints the reply
  python3 -m assistant.main --speak       you type, it says the reply
  python3 -m assistant.main --talk        you press Enter and talk
  python3 -m assistant.main --wake        you say its name and talk
  python3 -m assistant.main --teach-name  it learns how you say its name
"""

import argparse
import logging
import re
import threading
import time
from contextlib import closing

from . import config
from .router import Router
from .services import AIError
from .think import load_ai

log = logging.getLogger(__name__)
TEACH_TIMES = 6
QUESTION_TRIES = 3
# Who needs quiet, so the music pauses.
QUESTION = "question"
ANNOUNCEMENT = "announcement"
STOP = "stop"  # Said after the name, it stops the voice of the Pi.
QUIET_PIECES = 12  # 2.4 seconds to say "stop".
READY = "I am ready."
SAY_AGAIN = "Sorry, please say that again."
NOT_HEARD = "Sorry, I did not hear a question."


def read_typed():
    return input("You: ").strip()


def show_heard(router, text):
    """Print what was heard, and return the best guess of what was meant."""
    guess = router.guess(text)
    note = f" (heard: {text})" if guess != text else ""
    print(f"You: {guess}{note}", flush=True)
    return guess


def hear_online(listener, router, wake_word=None):
    """Send the last speech to the cloud AI. Return the text. Raises AIError."""
    text = router.ai.transcribe(bytes(listener.sound))
    if wake_word:
        text = wake_word.remove_name(text)
    if text.lower().strip(" .!?") in {"quit", "exit"}:
        text = STOP  # Only a typed "quit" ends the program.
    if text:
        print(f"You: {text} (online)", flush=True)
    return text


def make_talk_reader(listener, router):
    def read_spoken():
        typed = input("\nPress Enter, then talk (or type quit): ").strip()
        if typed:
            return typed
        router.pause(QUESTION)
        text = listener.listen(on_ready=lambda: print("Listening...", flush=True))
        if router.ai and listener.raw and not router.is_spoken_command(text):
            try:
                return hear_online(listener, router)
            except AIError as error:
                print(error)  # Go on with what Vosk heard.
        if not text:
            print("(I heard nothing)")
            return ""
        return show_heard(router, text)

    return read_spoken


def make_stoppable_say(listener, wake_word, speaker):
    """Return a say() that ends early when the user says "computer stop".

    The Pi is quiet for a moment when it hears its name. Then "stop" is easy
    to hear.
    """

    def speak(text):
        try:
            speaker.say(text)
        except Exception:
            # A sound problem must not stop the assistant.
            log.exception("Could not speak")

    def listen_for_stop(text, talking):
        own_words = sorted(set(re.findall(r"[a-z']+", text.lower())))
        # "computer stop" also teaches Vosk that the words come together.
        both = [f"{name} {STOP}" for name in wake_word.sounds]
        words = [*both, STOP, *wake_word.sounds]
        quiet = 0  # How many more pieces of sound to stay quiet.
        with closing(listener.spot(words, own_words)) as heard:
            for word in heard:
                if not talking.is_alive():
                    return
                if quiet:
                    quiet -= 1
                    if not quiet:
                        speaker.resume()
                elif word in own_words:
                    continue  # That was the Pi itself.
                if word in both or word == STOP:
                    print("(stopped)", flush=True)
                    speaker.stop()
                    return
                if word:
                    speaker.pause()
                    quiet = QUIET_PIECES

    def say(text):
        talking = threading.Thread(target=speak, args=(text,), daemon=True)
        talking.start()
        try:
            listen_for_stop(text, talking)
        except Exception as error:
            log.error("Could not listen for stop: %s", error)
            speaker.resume()
        talking.join()

    return say


def make_wake_reader(listener, wake_word, speaker, router):
    def has_question():
        """Return True if something was said after the name, also unknown words."""
        command = wake_word.get_command(listener.raw)
        return command is not None and (command != "" or listener.spoke_again)

    def is_name_and_question(text):
        """Return False if only the name was said, so the Pi keeps listening."""
        command = wake_word.get_command(text)
        if command is None:
            return True  # Not for us.
        if not command:
            print("(name heard)", flush=True)
            router.pause(QUESTION)  # Stop the music, to hear the question.
        if router.ai:
            return router.is_spoken_command(command)
        return router.understands(command)

    def is_enough(text):
        """Return True if the cloud AI could understand it already."""
        command = wake_word.get_command(text)
        return has_question() and not router.is_unfinished(command or "")

    def is_question(text):
        command = wake_word.get_command(text)
        return command == "" or router.understands(command or text)

    def listen_after(prompt):
        """Say the prompt, then return what the user says, or "" if nothing."""
        # The mic opens while the Pi talks, so no word of the user is lost.
        talking = threading.Thread(target=speaker.say, args=(prompt,), daemon=True)
        talking.start()
        for _ in range(QUESTION_TRIES):
            text = listener.listen(
                max_seconds=8,
                on_ready=lambda: print("Ask now...", flush=True),
                skip_while=talking.is_alive,
                is_complete=is_question,
            )
            # The name may come again. Skip it and wait for the question.
            command = wake_word.get_command(text)
            if command is None:
                command = text
            if command or not text:
                return command
        return ""

    def read_after_name():
        # Speech without the name is never printed or saved.
        text = listener.listen(
            max_seconds=None,
            is_complete=is_name_and_question,
            is_enough=is_enough if router.ai else None,
        )
        command = wake_word.get_command(text)
        if command is None:
            return ""  # No name.
        if command == STOP and speaker.stop():
            return ""  # It was a timer that talked.
        if router.ai and has_question() and not router.is_spoken_command(command):
            router.pause(QUESTION)
            try:
                text = hear_online(listener, router, wake_word)
                if not text:
                    print("Pi:", NOT_HEARD, flush=True)
                    speaker.say(NOT_HEARD)
                return text
            except AIError as error:
                if not router.understands(command):
                    print("Pi:", error, flush=True)
                    speaker.say(str(error))
                    return ""
        if not command:
            print("(no question after the name)", flush=True)
            return ""
        router.pause(QUESTION)
        if not router.understands(command):
            print(f"(not clear: {command})", flush=True)
            command = listen_after(SAY_AGAIN)
        if not command:
            print("Pi:", NOT_HEARD, flush=True)
            speaker.say(NOT_HEARD)
            return ""
        return show_heard(router, command)

    return read_after_name


def teach_name(listener):
    from .wake import pick_sounds, save_sounds

    heard = []
    print(f"Say only the name, {config.ASSISTANT_NAME}, each time.")
    for number in range(1, TEACH_TIMES + 1):
        input(f"\n{number} of {TEACH_TIMES}. Press Enter, then say it: ")
        text = listener.listen(
            max_seconds=5, on_ready=lambda: print("Listening...", flush=True)
        )
        print("It sounded like:", text or "(nothing)")
        heard.append(text)
    sounds = pick_sounds(heard)
    if not sounds:
        print("\nI could not learn the name. Nothing was saved. Please try again.")
        return
    save_sounds(sounds)
    print("\nSaved:", ", ".join(sounds))
    name = config.ASSISTANT_NAME.lower()
    if name not in config.WAKE_WORD:
        print(f"To use it, put WAKE_WORD={name} in the .env file.")


def run(router, read, say=None):
    while True:
        router.resume(QUESTION)  # The last question is finished.
        try:
            text = read()
        except EOFError:
            print()
            return
        except Exception as error:
            # A mic problem must not stop the assistant.
            log.error("Could not listen: %s", error)
            time.sleep(2)
            continue
        if text.lower() in {"quit", "exit"}:
            return
        if not text:
            continue
        router.pause(QUESTION)
        reply = router.reply(text)
        print("Pi:", reply, flush=True)
        if say:
            try:
                say(reply)
            except Exception:
                # A sound problem must not stop the assistant.
                log.exception("Could not speak")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--speak", action="store_true", help="say replies out loud")
    mode.add_argument("--talk", action="store_true", help="press Enter and talk")
    mode.add_argument("--wake", action="store_true", help="say the name and talk")
    mode.add_argument("--teach-name", action="store_true", help="learn the name")
    args = parser.parse_args()

    router = Router(ai=load_ai())
    speaker = listener = wake_word = None
    if args.speak or args.talk or args.wake:
        from .speak import Speaker

        print("Loading the voice...", flush=True)
        speaker = Speaker()
    if args.talk or args.wake or args.teach_name:
        from .listen import Listener
        from .wake import WakeWord

        print("Loading speech to text...", flush=True)
        phrases = []  # Teach mode must hear any word.
        if not args.teach_name:
            wake_word = WakeWord()
            phrases = wake_word.add_name(router.phrases(), router.parts())
        listener = Listener(phrases)
        print("Learning the room noise. Please stay quiet...", flush=True)
        listener.learn_noise()

    if args.teach_name:
        teach_name(listener)
        return

    def announce(text):
        print("\nPi:", text, flush=True)
        if speaker:
            router.pause(ANNOUNCEMENT)
            try:
                speaker.say(text)
            finally:
                router.resume(ANNOUNCEMENT)

    router.set_announcer(announce)
    say = speaker.say if speaker else None
    if args.wake:
        for text in (SAY_AGAIN, NOT_HEARD):
            speaker.prepare(text)
        read = make_wake_reader(listener, wake_word, speaker, router)
        say = make_stoppable_say(listener, wake_word, speaker)
        print(f"Say {config.WAKE_WORD} and your question. Press Ctrl+C to stop.", flush=True)
        try:
            speaker.say(READY)
        except Exception:
            log.exception("Could not speak")
    elif args.talk:
        read = make_talk_reader(listener, router)
    else:
        read = read_typed
        print("Type a question. Type quit to stop.")
    router.start()
    run(router, read, say)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
