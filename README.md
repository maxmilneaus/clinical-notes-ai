# On-Device Case Notes

**A privacy-first experiment in clinical documentation**

A local AI system for automating clinical case notes. All processing happens on your machine—no data leaves your computer.

[Read the full story behind this project](https://maxmilne.com/notes/clinical-notes-ai)

---

## Overview

This tool automates the formatting of clinical case notes using on-device LLMs. Instead of recording sessions live (which creates privacy concerns and shifts the therapeutic dynamic), you record your own reflections after the session and have them structured by a local AI.

**The pipeline:**

1. **Record** your post-session reflections as an audio file
2. **Transcribe** using on-device transcription (Mac Whisper)
3. **Process** through a local LLM prompt chain (LM Studio)
4. **Review** the structured case note in your Obsidian vault

---

## Why Local?

- **Privacy**: Client data never leaves your machine
- **Security**: No supply-chain vulnerabilities from cloud APIs
- **Therapeutic Integrity**: No "AI in the room" during sessions
- **File Over App**: Your data stays in universal formats (Markdown) that you control

---

## Requirements

- macOS (for Quick Action integration)
- Python 3.8+
- [LM Studio](https://lmstudio.ai/) running locally
- `requests` and `PyYAML` libraries

**Tested with:**
- Model: Gemma 3 27B (via LM Studio)
- Hardware: MacBook Pro M1 Max, 32GB RAM

---

## Installation

1. Clone this repository
2. Create and activate a Python virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure LM Studio to run locally on `http://localhost:1234`
5. Copy `config_example.yaml` to `config.yaml`, then update paths and model names for your machine
6. Customize the prompts in `Prompts/` to match your clinical voice
7. Optional: run the installer to add the Finder Quick Action:
   ```bash
   ./install.sh
   ```

The installer adds a macOS Quick Action called **Generate Case Note**. It creates a local `.venv`, installs `requirements.txt`, and configures the Quick Action to prefer that environment. It does not replace your need to keep LM Studio running, keep `config.yaml` current, or review the generated note.

---

## Folder Structure

Organise client files within an encrypted Obsidian vault:

```
/Volumes/Clients/                 # Encrypted macOS volume
└── Client Name/                  # Template for each client
    ├── Documents/                # Intake forms, assessments
    ├── Representations/          # Client-created content
    ├── Transcriptions/           # Voice-recorded summaries
    │   ├── S1 - Transcription.md  # ← Input
    │   └── S2 - Transcription.md
    ├── S1 - Case Note.md         # ← Output
    └── S2 - Case Note.md
```

---

## Usage

1. **Do the session** (no recording, no AI present)
2. **Immediately after:** Voice-record a rough summary using [Mac Whisper](https://goodsnooze.gumroad.com/l/macwhisper)
3. **Drop the transcription** into your Obsidian vault at `S1 - Transcription.md`
4. **Right-click → Quick Actions → Generate Case Note** (runs the Python script)
5. **Review and edit** the output in `S1 - Case Note.md`

You can also run the script directly:

```bash
python3 generate_case_note.py "/path/to/Client/Transcriptions/S1 - Transcription.md" --config "/path/to/config.yaml"
```

The script expects transcription filenames like `S1 - Transcription.md`. The generated note is written in the client folder as `S1 - Case Note.md`. If a note with that name already exists, the script stops rather than overwriting it. Re-run with `--overwrite`, or choose a different destination with `--output`.

To check paths and configuration without calling LM Studio or writing a note:

```bash
python3 generate_case_note.py "/path/to/Client/Transcriptions/S1 - Transcription.md" --config "/path/to/config.yaml" --dry-run
```

---

## Daily Use

For day-to-day use, keep the workflow simple:

1. Start LM Studio and confirm the local server is running
2. Load the model named in `config.yaml`
3. Save the transcript in the client's `Transcriptions/` folder
4. Run the Quick Action or command-line script
5. Open the generated Markdown note in Obsidian and edit it before filing

---

## Safety and Review

This project is local-first and designed for clinician-controlled documentation. It is not a medical device, diagnostic tool, risk assessment tool, or substitute for clinical judgement.

Treat every generated note as a draft. Check names, dates, session numbers, clinical meaning, omissions, overstatements, and anything that could affect care, privacy, or records compliance. The AI can help with structure and wording; you remain responsible for the final clinical note.

---

## The Prompt Chain

The system uses a 2-step prompt chain:

1. **Main Body** (`Prompts/main_body.md`): Generates the narrative case note
2. **Dot Points** (`Prompts/dot_points.md`): Extracts themes, goals, and next session plans

Chunking prompts to specific tasks improves output quality, adherence, and speed. You'll need to tailor these to your own clinical voice—expect to iterate 3-5 times before landing on something usable.

---

## The Philosophy

**AI can manage the formatting. Not the reflecting.**

The act of recalling and verbalising the session is where clinical synthesis happens. This tool automates what comes after—the administrative slog that pulls you out of clinical headspace.

---

## Limitations

- Requires comfort with local LLM setup
- macOS-specific Quick Actions integration
- Prompts tuned to a collaborative, non-directive, Australian English therapeutic voice
- Basic setup and API errors are reported in the terminal/log output, but this is still a prototype
- Working prototype, not production software

**Important:** This is not a medical device. You are responsible for reviewing all output for clinical accuracy.

---

## Troubleshooting

**LM Studio is not responding**

- Open LM Studio, load the model, and start the local server
- Check that `config.yaml` uses `http://localhost:1234/v1/chat/completions`
- If the request times out, try a smaller model, shorter transcript, or a longer `timeout_seconds`

**The script cannot find `config.yaml`**

- Copy `config_example.yaml` to `config.yaml`
- Check the path you pass with `--config` when running manually
- If using the Quick Action, make sure the workflow points at this repository's script and that your config is in the location expected by your local setup

**The script cannot find a prompt file**

- The prompt filenames in `config.yaml` must match the files in `Prompts/`
- This repository currently uses `main_body.md` and `dot_points.md`
- Filenames are case-sensitive on some systems, so `Main Body.md` and `main_body.md` are not always equivalent

**The Quick Action is not visible**

- Run `./install.sh` again from this repository
- In Finder, right-click a Markdown transcription file and look under **Quick Actions**
- Relaunch Finder if it does not appear immediately: Option-right-click the Finder icon in the Dock, then choose **Relaunch**
- Check macOS Settings -> Privacy & Security -> Extensions if Quick Actions are disabled

**The output is not where expected**

- Use transcription filenames like `S1 - Transcription.md`
- Put transcripts inside a `Transcriptions/` folder under the client folder
- The generated note is written one level above `Transcriptions/`, for example `Client Name/S1 - Case Note.md`

---

## License

MIT — use freely, modify, share.

---

**How this was made:** This code was "vibe coded"—written through conversation with AI assistants (Roo Code and Claude Code). My contribution is the structure and prompt chains, which I hand-wrote and tested against my preferred clinical outcomes. The AI handled the Python syntax.

*Built by a therapist using AI tools, not a coder learning therapy. Expect rough edges and thoughtful intentions.*
