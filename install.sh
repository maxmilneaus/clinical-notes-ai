#!/bin/bash

# Install Clinical Notes AI Quick Action
# Run this script to install the right-click menu item in Finder

set -euo pipefail

echo "Installing Clinical Notes AI Quick Action..."

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
WORKFLOW_BUNDLE_ID="com.maxmilne.generate-case-note"
VENV_DIR="$SCRIPT_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"

# Check if Python script exists
if [ ! -f "$SCRIPT_DIR/generate_case_note.py" ]; then
    echo "Error: generate_case_note.py not found in $SCRIPT_DIR"
    exit 1
fi

if [ ! -f "$SCRIPT_DIR/config.yaml" ]; then
    if [ -f "$SCRIPT_DIR/config_example.yaml" ]; then
        cp "$SCRIPT_DIR/config_example.yaml" "$SCRIPT_DIR/config.yaml"
        echo "Created config.yaml from config_example.yaml"
        echo "Review config.yaml before generating production notes."
    else
        echo "Warning: config.yaml is missing and config_example.yaml was not found."
    fi
else
    echo "Using existing config.yaml"
fi

if command -v python3 >/dev/null 2>&1; then
    if [ ! -x "$VENV_PYTHON" ]; then
        echo "Creating local Python virtualenv at $VENV_DIR..."
        python3 -m venv "$VENV_DIR"
    else
        echo "Using existing virtualenv at $VENV_DIR"
    fi

    if [ -f "$SCRIPT_DIR/requirements.txt" ]; then
        echo "Installing Python dependencies from requirements.txt..."
        "$VENV_PYTHON" -m pip install --upgrade pip
        "$VENV_PYTHON" -m pip install -r "$SCRIPT_DIR/requirements.txt"
    else
        echo "Warning: requirements.txt not found; skipping dependency install."
    fi
else
    echo "Warning: python3 was not found. The Quick Action will try python3 at runtime."
fi

# Create the Quick Action Services directory if it doesn't exist
SERVICES_DIR="$HOME/Library/Services"
mkdir -p "$SERVICES_DIR"

# Create the Automator workflow
WORKFLOW_NAME="Generate Case Note.workflow"
WORKFLOW_PATH="$SERVICES_DIR/$WORKFLOW_NAME"

# Remove old version if it is this workflow
if [ -d "$WORKFLOW_PATH" ]; then
    EXISTING_BUNDLE_ID="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$WORKFLOW_PATH/Contents/Info.plist" 2>/dev/null || true)"
    if [ "$EXISTING_BUNDLE_ID" != "$WORKFLOW_BUNDLE_ID" ]; then
        echo "Error: $WORKFLOW_PATH already exists but is not the Clinical Notes AI workflow."
        echo "Found bundle id: ${EXISTING_BUNDLE_ID:-none}"
        echo "Not overwriting it."
        exit 1
    fi
    echo "Replacing existing Clinical Notes AI Quick Action..."
    rm -rf "$WORKFLOW_PATH"
fi

# Create the workflow bundle structure
mkdir -p "$WORKFLOW_PATH/Contents"

# Create Info.plist
cat > "$WORKFLOW_PATH/Contents/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIdentifier</key>
    <string>com.maxmilne.generate-case-note</string>
    <key>CFBundleName</key>
    <string>Generate Case Note</string>
    <key>CFBundleVersion</key>
    <string>1.0</string>
</dict>
</plist>
EOF

# Create the workflow document with the correct path
SCRIPT_DIR_SHELL="$(printf '%q' "$SCRIPT_DIR")"
SCRIPT_DIR_XML="$(printf '%s' "$SCRIPT_DIR_SHELL" | sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g')"

cat > "$WORKFLOW_PATH/Contents/document.wflow" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>AMApplicationBuild</key>
    <string>521.1</string>
    <key>AMApplicationVersion</key>
    <string>2.11</string>
    <key>AMDocumentVersion</key>
    <string>2</string>
    <key>actions</key>
    <array>
        <dict>
            <key>action</key>
            <dict>
                <key>AMActionVersion</key>
                <string>2.0.3</string>
                <key>ActionBundlePath</key>
                <string>/System/Library/Automator/Run Shell Script.action</string>
                <key>ActionName</key>
                <string>Run Shell Script</string>
                <key>ActionParameters</key>
                <dict>
                    <key>COMMAND_STRING</key>
                    <string>set -u

SCRIPT_DIR=$SCRIPT_DIR_XML
LOG_DIR="\$HOME/Library/Logs/Clinical Notes AI"
LOG_FILE="\$LOG_DIR/quick_action.log"
mkdir -p "\$LOG_DIR"

notify() {
    /usr/bin/osascript -e "display notification \"\$2\" with title \"Clinical Notes AI\" subtitle \"\$1\"" >/dev/null 2>&amp;1 || true
}

{
    echo "---- \$(date '+%Y-%m-%d %H:%M:%S') Generate Case Note ----"

    if [ "\$#" -eq 0 ]; then
        echo "No files were provided by Finder."
        notify "No file selected" "Choose a transcription markdown file in Finder."
        exit 1
    fi

    if [ -x "\$SCRIPT_DIR/.venv/bin/python" ]; then
        PYTHON="\$SCRIPT_DIR/.venv/bin/python"
    elif command -v python3 >/dev/null 2>&amp;1; then
        PYTHON="python3"
    else
        echo "python3 was not found and \$SCRIPT_DIR/.venv/bin/python is unavailable."
        notify "Setup needed" "Run install.sh again after installing Python 3."
        exit 1
    fi

    STATUS=0
    for f in "\$@"; do
        echo "Generating case note for: \$f"
        if "\$PYTHON" "\$SCRIPT_DIR/generate_case_note.py" "\$f"; then
            echo "Success: \$f"
            notify "Case note generated" "\$(basename "\$f")"
        else
            STATUS=\$?
            echo "Failed with status \$STATUS: \$f"
            notify "Generation failed" "See \$LOG_FILE"
        fi
    done

    exit "\$STATUS"
} >> "\$LOG_FILE" 2&gt;&amp;1</string>
                    <key>inputMethod</key>
                    <integer>1</integer>
                    <key>shell</key>
                    <string>/bin/bash</string>
                </dict>
                <key>BundleIdentifier</key>
                <string>com.apple.RunShellScript</string>
                <key>Class Name</key>
                <string>RunShellScriptAction</string>
            </dict>
        </dict>
    </array>
    <key>workflowMetaData</key>
    <dict>
        <key>InputType</key>
        <string>com.apple.cocoa.path</string>
        <key>workflowType</key>
        <string>QuickAction</string>
    </dict>
</dict>
</plist>
EOF

echo "Quick Action installed!"
echo ""
echo "Location: $WORKFLOW_PATH"
echo ""
echo "How to use:"
echo "1. Start LM Studio with your model loaded"
echo "2. Right-click any 'S[X] - Transcription.md' file in Finder"
echo "3. Select 'Quick Actions' → 'Generate Case Note'"
echo "4. The case note will be generated in the same folder"
echo ""
echo "Troubleshooting:"
echo "- If the Quick Action doesn't appear immediately, restart Finder:"
echo "  Option + Right-click Finder icon → Relaunch"
echo "- Make sure LM Studio is running with the API server started"
echo "- Ensure your config.yaml is properly set up"
echo "- Quick Action logs are written to: \$HOME/Library/Logs/Clinical Notes AI/quick_action.log"
