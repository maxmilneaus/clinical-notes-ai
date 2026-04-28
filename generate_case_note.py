#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import json
import logging
import re
import requests
from pathlib import Path
import sys
import yaml

SESSION_TRANSCRIPTION_RE = re.compile(r"^S(?P<session_num>\d+)\s+-\s+Transcription\.md$", re.IGNORECASE)


class GenerationError(Exception):
    """Raised for expected generation/preflight failures."""


# --- Configuration Loader ---

def load_config(config_path: Path) -> dict:
    """Loads the YAML configuration file."""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        raise GenerationError(f"Configuration file not found at {config_path}")
    except yaml.YAMLError as e:
        raise GenerationError(f"Error parsing YAML configuration file: {e}")
    except Exception as e:
        raise GenerationError(f"An unexpected error occurred while loading the config: {e}")

# --- Core Functions ---

def read_file_content(file_path: Path) -> str:
    """Reads the content of a file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        raise GenerationError(f"File not found at {file_path}")
    except Exception as e:
        raise GenerationError(f"Error reading file {file_path}: {e}")

def call_lm_studio(system_prompt: str, user_content: str, api_config: dict, model: str = None) -> str:
    """
    Sends a request to the LM Studio API using provided configuration.
    """
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": model or api_config.get("default_model", "local-model"),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ],
        "temperature": api_config.get("parameters", {}).get("temperature", 0.7),
        "max_tokens": api_config.get("parameters", {}).get("max_tokens", 4000),
        "stream": False
    }
    timeout = api_config.get("timeout_seconds", 300)
    api_url = api_config.get("url")

    if not api_url:
        raise GenerationError("API URL not found in configuration. Please check your config.yaml.")

    logging.info(f"Sending request to LM Studio (model: {payload['model']})...")
    
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=timeout)
        response.raise_for_status()
        response_data = response.json()
        
        if response_data.get("choices") and len(response_data["choices"]) > 0:
            content = response_data["choices"][0].get("message", {}).get("content")
            if content:
                logging.info("LLM response received successfully.")
                return content.strip()
        
        logging.error("Error: Could not extract content from LLM response.")
        logging.debug("Full response data: %s", json.dumps(response_data, indent=2))
        return "Error: Invalid response structure from LLM."

    except requests.exceptions.Timeout:
        logging.error(f"Error: Request to LM Studio timed out after {timeout} seconds.")
        return "Error: API call timed out."
    except requests.exceptions.RequestException as e:
        logging.error(f"Error calling LM Studio API: {e}")
        return f"Error: API call failed - {e}"
    except json.JSONDecodeError:
        logging.error("Error: Could not decode JSON response from LM Studio.")
        return "Error: Invalid JSON response from LLM."

def write_to_file(file_path: Path, content: str):
    """Writes content to a file."""
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        logging.info(f"Successfully wrote case note to: {file_path}")
    except Exception as e:
        raise GenerationError(f"Error writing to file {file_path}: {e}")

def clean_llm_output(content: str) -> str:
    """Removes unwanted tags (e.g., <think>) from the LLM output."""
    cleaned_content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
    return cleaned_content.strip()

def resolve_config_path(config_arg: str, project_root: Path) -> Path:
    """Resolves the requested config path or the repo-local default."""
    if config_arg:
        return Path(config_arg).expanduser().resolve()
    return project_root / "config.yaml"

def resolve_prompts_base_dir(config: dict, project_root: Path, config_path: Path) -> Path:
    """Finds the prompts directory, preferring the repo default unless a valid override exists."""
    default_prompts_dir = project_root / "Prompts"
    configured_path = config.get("paths", {}).get("prompt_templates")

    if configured_path:
        configured = Path(configured_path).expanduser()
        candidates = [configured] if configured.is_absolute() else [
            config_path.parent / configured,
            project_root / configured,
        ]
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved.is_dir():
                return resolved
        logging.warning(
            "Configured prompt_templates path was not usable (%s); falling back to repo Prompts directory.",
            configured_path,
        )

    if default_prompts_dir.is_dir():
        return default_prompts_dir

    raise GenerationError(f"Prompts directory not found at expected path: {default_prompts_dir}")

def normalize_prompt_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())

def resolve_prompt_path(prompts_base_dir: Path, prompt_filename: str) -> Path:
    """Resolves prompt filenames exactly, then with a tolerant normalized-name match."""
    prompt_path = prompts_base_dir / prompt_filename
    if prompt_path.is_file():
        return prompt_path

    wanted = normalize_prompt_name(Path(prompt_filename).stem)
    matches = [
        path for path in prompts_base_dir.iterdir()
        if path.is_file() and normalize_prompt_name(path.stem) == wanted
    ]
    if len(matches) == 1:
        return matches[0]

    raise GenerationError(f"Prompt template '{prompt_filename}' not found in {prompts_base_dir}")

def parse_session_filename(filename: str) -> str:
    """Extracts the numeric session id from names like 'S1 - Transcription.md'."""
    match = SESSION_TRANSCRIPTION_RE.match(filename)
    if not match:
        raise GenerationError(
            f"Invalid transcription filename '{filename}'. Expected format: 'S1 - Transcription.md'."
        )
    return match.group("session_num")

def build_output_path(transcription_path: Path, naming_config: dict, output_arg: str = None) -> Path:
    """Builds the case note output path from an explicit destination or session naming pattern."""
    if output_arg:
        return Path(output_arg).expanduser().resolve()

    session_num = parse_session_filename(transcription_path.name)
    client_directory = transcription_path.parent.parent
    output_filename = naming_config.get('case_note', 'S{session_num} - Case Note.md').format(session_num=session_num)
    return client_directory / output_filename

def ensure_output_writable(output_path: Path, overwrite: bool):
    """Refuses to overwrite an existing output unless explicitly allowed."""
    if output_path.exists() and not overwrite:
        raise GenerationError(
            f"Output file already exists at {output_path}. Re-run with --overwrite or choose a new path with --output."
        )

# --- Main Orchestration ---

def main():
    """Main function to orchestrate the case note generation."""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser(description="Generate a clinical case note from a transcription file using a config-driven workflow.")
    parser.add_argument("transcription_file_path", type=str, help="Full path to the transcription .md file.")
    parser.add_argument("--config", type=str, help="Path to the system configuration YAML file.")
    parser.add_argument("--output", type=str, help="Explicit destination for the generated case note.")
    parser.add_argument("--overwrite", action="store_true", help="Allow writing over an existing output file.")
    parser.add_argument("--dry-run", action="store_true", help="Validate paths and configuration without calling the LLM API or writing output.")
    args = parser.parse_args()

    try:
        # --- Load Configuration ---
        project_root = Path(__file__).resolve().parent
        config_path = resolve_config_path(args.config, project_root)
        if not config_path.is_file():
            raise GenerationError(f"config.yaml not found at the specified or default path: {config_path}")

        config = load_config(config_path)
        api_config = config.get('llm_api', {})
        tools_config = config.get('tools', [])
        naming_config = config.get('naming_patterns', {})
        
        # --- Tool and Prompt Setup ---
        case_note_tool = next((tool for tool in tools_config if tool.get('name') == 'case_note_generator'), None)
        if not case_note_tool:
            raise GenerationError("Tool 'case_note_generator' not found in config.yaml.")
            
        prompts_base_dir = resolve_prompts_base_dir(config, project_root, config_path)
        chain_steps = sorted(case_note_tool.get('chain', []), key=lambda x: x.get('step', 0))
        prompt_paths = []
        for step in chain_steps:
            prompt_filename = step.get('prompt_template')
            if not prompt_filename:
                logging.warning(f"Skipping step {step.get('name')} due to missing 'prompt_template'.")
                continue
            prompt_paths.append((step, resolve_prompt_path(prompts_base_dir, prompt_filename)))

        # --- Path and File Processing ---
        transcription_path = Path(args.transcription_file_path).expanduser().resolve()
        if not transcription_path.is_file():
            raise GenerationError(f"Transcription file not found at {transcription_path}")

        output_path = build_output_path(transcription_path, naming_config, args.output)
        ensure_output_writable(output_path, args.overwrite)

        logging.info(f"Processing transcription: {transcription_path}")
        logging.info(f"Output will be saved to: {output_path}")

        if args.dry_run:
            print("\nDry run complete. No API calls were made and no files were written.")
            print(f"Transcription: {transcription_path}")
            print(f"Output: {output_path}")
            print(f"Prompts: {prompts_base_dir}")
            print(f"Steps: {len(prompt_paths)}")
            return

        # --- Read Transcription and Execute Prompt Chain ---
        transcription_content = read_file_content(transcription_path)
        
        final_content = []
        for step, prompt_path in prompt_paths:
            logging.info(f"\n--- Executing Step: {step.get('name')} ---")
            logging.info(f"Reading prompt from: {prompt_path}")
            prompt_template = read_file_content(prompt_path)
            
            llm_output = call_lm_studio(
                system_prompt=prompt_template,
                user_content=transcription_content,
                api_config=api_config,
                model=step.get("model")
            )
            
            if "Error:" in llm_output:
                raise GenerationError(f"Failed to execute step '{step.get('name')}'.")
                
            final_content.append(llm_output)

        # --- Combine and Write Final Output ---
        final_case_note_content = "\n\n".join(final_content)
        cleaned_content = clean_llm_output(final_case_note_content)
        write_to_file(output_path, cleaned_content)

        print("\n------------------------------------")
        print("Case note generation process complete!")
        print("------------------------------------")
    except GenerationError as e:
        logging.error(e)
        sys.exit(1)

if __name__ == "__main__":
    main()
