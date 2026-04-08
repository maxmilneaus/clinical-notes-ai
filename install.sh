#!/bin/bash

# Install Clinical Notes AI Quick Action
# Run this script to install the right-click menu item in Finder

set -e

echo "Installing Clinical Notes AI Quick Action..."

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Check if Python script exists
if [ ! -f "$SCRIPT_DIR/generate_case_note.py" ]; then
    echo "Error: generate_case_note.py not found in $SCRIPT_DIR"
    exit 1
fi

# Create the Quick Action Services directory if it doesn't exist
SERVICES_DIR="$HOME/Library/Services"
mkdir -p "$SERVICES_DIR"

# Create the Automator workflow
WORKFLOW_NAME="Generate Case Note.workflow"
WORKFLOW_PATH="$SERVICES_DIR/$WORKFLOW_NAME"

# Remove old version if exists
if [ -d "$WORKFLOW_PATH" ]; then
    echo "Removing old Quick Action..."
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
PYTHON_SCRIPT_PATH="$SCRIPT_DIR/generate_case_note.py"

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
                    <string>for f in "\$@"
do
    python3 "$PYTHON_SCRIPT_PATH" "\$f"
done</string>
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
