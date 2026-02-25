"""CLI entry point for audio_tools commands."""
import sys
from audio_tools.mp4_to_m4a import main as m4a

def main():
    """Dispatch audio_tools subcommands."""
    # Map commands to functions
    comandos = {
        "mp4_to_m4a": m4a
    }

    # Get command or use default
    cmd = sys.argv[1] if len(sys.argv) > 1 else "mp4_to_m4a"

    # Run if it exists, otherwise show error
    if cmd in comandos:
        comandos[cmd]()
    else:
        print(f"Error: '{cmd}' not found. Available commands: {list(comandos.keys())}")

if __name__ == "__main__":
    main()
