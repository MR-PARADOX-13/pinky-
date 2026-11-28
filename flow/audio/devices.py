"""Print the input devices Pinky can record from: python -m flow.audio.devices"""

from flow.audio.capture import MicrophoneError, list_input_devices


def main():

    try:
        devices = list_input_devices()
    except MicrophoneError as error:
        print(error)
        return 1

    if not devices:
        print("No microphones found.")
        return 1

    for device in devices:
        marker = "*" if device["is_default"] else " "
        print(
            f"{marker} {device['index']:>3}  {device['name']}  "
            f"[{device['host_api']}, {device['channels']} ch, "
            f"{device['default_samplerate']:.0f} Hz]"
        )

    print("\n* = system default. Set PINKY_INPUT_DEVICE in .env to choose another.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
