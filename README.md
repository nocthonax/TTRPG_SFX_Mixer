## Demo

[▶️ Watch the demo video](https://github.com/nocthonax/TTRPG_SFX_Mixer/blob/main/TransitionDemo.mp4)

# TTRPG Sound Mixer - Setup Guide

## Installation Steps

1. **Download Python 3.12.9**
   - Get it from: https://www.python.org/downloads/release/python-3129/
   - During installation, check "Add Python to PATH"

2. **Install FFmpeg**
   
   With Chocolatey (recommended):
   ```bash
   choco install ffmpeg
   ```
   
   Or do it manually if you don't like choco:
   - Download from: https://ffmpeg.org/download.html
   - Extract and add to system PATH

3. **Install Python dependencies**
   ```bash
   py -3.12 -m pip install pygame pydub
   ```

4. **Verify installation**
   ```bash
   py -3.12 --version
   py -3.12 -m pip list
   ffmpeg -version
   ```
   
   Should show something like:
   ```
   Python 3.12.9
   Package    Version
   ---------- -------
   pip        24.3.1
   pydub      0.25.1
   pygame     2.6.1
   ```

5. **Get the file**
   - Download from: https://github.com/nocthonax/TTRPG_SFX_Mixer/blob/main/ttrpg_mixer.py

6. **Run it**
   ```bash
   py -3.12 ttrpg_mixer.py
   ```

7. **???**

8. **Profit**

## Troubleshooting

- If `py -3.12` doesn't work, try just `python` or `python3`
- Make sure FFmpeg is in your PATH (restart terminal after installing)
- If you get audio errors, try restarting after installing FFmpeg
