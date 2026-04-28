from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import generate_case_note as gen


def test_resolves_repo_prompts_when_config_override_is_not_usable(tmp_path):
    project_root = tmp_path / "repo"
    prompts_dir = project_root / "Prompts"
    prompts_dir.mkdir(parents=True)
    config_path = project_root / "config.yaml"

    resolved = gen.resolve_prompts_base_dir(
        {"paths": {"prompt_templates": "old/missing/path"}},
        project_root,
        config_path,
    )

    assert resolved == prompts_dir


def test_resolves_prompt_template_with_normalized_name(tmp_path):
    prompts_dir = tmp_path / "Prompts"
    prompts_dir.mkdir()
    prompt_path = prompts_dir / "main_body.md"
    prompt_path.write_text("prompt", encoding="utf-8")

    assert gen.resolve_prompt_path(prompts_dir, "Main Body.md") == prompt_path


def test_uses_valid_config_prompt_override(tmp_path):
    project_root = tmp_path / "repo"
    project_root.mkdir()
    config_dir = tmp_path / "config"
    prompts_dir = config_dir / "Prompt Templates"
    prompts_dir.mkdir(parents=True)
    config_path = config_dir / "config.yaml"

    resolved = gen.resolve_prompts_base_dir(
        {"paths": {"prompt_templates": "Prompt Templates"}},
        project_root,
        config_path,
    )

    assert resolved == prompts_dir.resolve()


def test_session_filename_parsing_and_output_path(tmp_path):
    transcription_path = tmp_path / "Client" / "Transcriptions" / "S12 - Transcription.md"

    output_path = gen.build_output_path(
        transcription_path,
        {"case_note": "S{session_num} - Case Note.md"},
    )

    assert gen.parse_session_filename(transcription_path.name) == "12"
    assert output_path == tmp_path / "Client" / "S12 - Case Note.md"


@pytest.mark.parametrize(
    "filename",
    [
        "Session 1 - Transcription.md",
        "S1-Transcription.md",
        "S1 - Transcript.md",
    ],
)
def test_invalid_session_filenames_are_rejected(filename):
    with pytest.raises(gen.GenerationError):
        gen.parse_session_filename(filename)


def test_output_refuses_existing_file_without_overwrite(tmp_path):
    output_path = tmp_path / "S1 - Case Note.md"
    output_path.write_text("existing", encoding="utf-8")

    with pytest.raises(gen.GenerationError, match="already exists"):
        gen.ensure_output_writable(output_path, overwrite=False)

    gen.ensure_output_writable(output_path, overwrite=True)


def test_call_lm_studio_uses_step_model_when_provided(monkeypatch):
    captured_payloads = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}]}

    def fake_post(url, headers, json, timeout):
        captured_payloads.append(json)
        return FakeResponse()

    monkeypatch.setattr(gen.requests, "post", fake_post)

    result = gen.call_lm_studio(
        "system",
        "user",
        {
            "url": "http://localhost:1234/v1/chat/completions",
            "default_model": "default-model",
        },
        model="step-model",
    )

    assert result == "ok"
    assert captured_payloads[0]["model"] == "step-model"


def test_call_lm_studio_uses_default_model_without_step_model(monkeypatch):
    captured_payloads = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}]}

    def fake_post(url, headers, json, timeout):
        captured_payloads.append(json)
        return FakeResponse()

    monkeypatch.setattr(gen.requests, "post", fake_post)

    gen.call_lm_studio(
        "system",
        "user",
        {
            "url": "http://localhost:1234/v1/chat/completions",
            "default_model": "default-model",
        },
    )

    assert captured_payloads[0]["model"] == "default-model"
