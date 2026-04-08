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

# --- Configuration Loader ---

def load_config(config_path: Path) -> dict:
    """Loads the YAML configuration file."""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logging.error(f"Configuration file not found at {config_path}")
        sys.exit(1)
    except yaml.YAMLError as e:
        logging.error(f"Error parsing YAML configuration file: {e}")
        sys.exit(1)
    except Exception as e:
        logging.error(f"An unexpected error occurred while loading the config: {e}")
        sys.exit(1)

# --- Core Functions ---

def read_file_content(file_path: Path) -> str:
    """Reads the content of a file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        logging.error(f"File not found at {file_path}")
        sys.exit(1)
    except Exception as e:
        logging.error(f"Error reading file {file_path}: {e}")
        sys.exit(1)

def call_lm_studio(system_prompt: str, user_content: str, api_config: dict) -> str:
    """
    Sends a request to the LM Studio API using provided configuration.
    """
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": api_config.get("default_model", "local-model"),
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
        logging.error("API URL not found in configuration. Please check your config.yaml.")
        sys.exit(1)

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
        logging.error(f"Error writing to file {file_path}: {e}")
        sys.exit(1)

def clean_llm_output(content: str) -> str:
    """Removes unwanted tags (e.g., <think>) from the LLM output."""
    cleaned_content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
    return cleaned_content.strip()

# --- Main Orchestration ---

def main():
    """Main function to orchestrate the case note generation."""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser(description="Generate a clinical case note from a transcription file using a config-driven workflow.")
    parser.add_argument("transcription_file_path", type=str, help="Full path to the transcription .md file.")
    parser.add_argument("--config", type=str, help="Path to the system configuration YAML file.")
    args = parser.parse_args()

    # --- Load Configuration ---
    if args.config:
        config_path = Path(args.config).resolve()
    else:
        script_dir = Path(__file__).resolve().parent
        project_root = script_dir.parent
        config_path = project_root / "config.yaml"

    if not config_path.is_file():
        logging.error(f"Critical Error: config.yaml not found at the specified or default path: {config_path}")
        sys.exit(1)

    config = load_config(config_path)
    api_config = config.get('llm_api', {})
    tools_config = config.get('tools', [])
    naming_config = config.get('naming_patterns', {})
    
    # --- Tool and Prompt Setup ---
    case_note_tool = next((tool for tool in tools_config if tool.get('name') == 'case_note_generator'), None)
    if not case_note_tool:
        logging.error("Tool 'case_note_generator' not found in config.yaml.")
        sys.exit(1)
        
    prompts_base_dir = project_root / "Prompts"
    if not prompts_base_dir.is_dir():
        logging.error(f"Prompts directory not found at expected path: {prompts_base_dir}")
        sys.exit(1)

    # --- Path and File Processing ---
    transcription_path = Path(args.transcription_file_path).resolve()
    if not transcription_path.is_file():
        logging.error(f"Error: Transcription file not found at {transcription_path}")
        sys.exit(1)

    try:
        # Infer the output path based on the input path, as originally designed.
        session_identifier = transcription_path.name.split(" - Transcription.md")[0].replace("S", "")
        client_directory = transcription_path.parent.parent
        output_filename = naming_config.get('case_note', 'S{session_num} - Case Note.md').format(session_num=session_identifier)
        output_path = client_directory / output_filename
    except (KeyError, IndexError) as e:
        logging.error(f"Could not determine output path from filename '{transcription_path.name}'. Ensure it follows the 'S[X] - Transcription.md' format.")
        sys.exit(1)

    logging.info(f"Processing transcription: {transcription_path}")
    logging.info(f"Output will be saved to: {output_path}")

    # --- Read Transcription and Execute Prompt Chain ---
    transcription_content = read_file_content(transcription_path)
    
    final_content = []
    for step in sorted(case_note_tool.get('chain', []), key=lambda x: x['step']):
        prompt_filename = step.get('prompt_template')
        if not prompt_filename:
            logging.warning(f"Skipping step {step.get('name')} due to missing 'prompt_template'.")
            continue
        
        prompt_path = prompts_base_dir / prompt_filename
        logging.info(f"\n--- Executing Step: {step.get('name')} ---")
        logging.info(f"Reading prompt from: {prompt_path}")
        prompt_template = read_file_content(prompt_path)
        
        llm_output = call_lm_studio(
            system_prompt=prompt_template,
            user_content=transcription_content,
            api_config=api_config
        )
        
        if "Error:" in llm_output:
            logging.error(f"Failed to execute step '{step.get('name')}'. Exiting.")
            sys.exit(1)
            
        final_content.append(llm_output)

    # --- Combine and Write Final Output ---
    final_case_note_content = "\n\n".join(final_content)
    cleaned_content = clean_llm_output(final_case_note_content)
    write_to_file(output_path, cleaned_content)

    print("\n------------------------------------")
    print("Case note generation process complete!")
    print("------------------------------------")

if __name__ == "__main__":
    main()