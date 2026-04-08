# Example Client Folder Structure

This is a template for organising client files within an encrypted Obsidian vault.

## Folder Structure

```
/Volumes/Clients/                 # Encrypted macOS volume (or your preferred location)
└── Client Name/                    # Copy this template for each new client
    ├── Documents/                  # Intake forms, assessments, etc.
    ├── Representations/            # Client-created content (art, diagrams)
    ├── Transcriptions/             # Voice-recorded summaries (INPUT)
    │   └── S1 - Transcription.md
    └── S1 - Case Note.md           # Generated case note (OUTPUT)
```

## Naming Convention

Files follow the pattern: `S{session_number} - {type}.md`

- `S1 - Transcription.md` — Your voice memo transcript (input)
- `S1 - Case Note.md` — The generated case note (output)

## Usage

1. Create a new folder for each client by copying this structure
2. Place transcription files in `Transcriptions/`
3. Run the Quick Action on `S1 - Transcription.md`
4. The case note appears as `S1 - Case Note.md` in the client folder

## Security Note

Store this on an encrypted volume. The ideal setup is a separate computer entirely for clinical work. For now, an encrypted volume with password protection beyond the computer login is "good enough" for this workflow's privacy standards.
