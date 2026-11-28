#!/usr/bin/env python3
"""MathInk Studio: local teacher-facing lesson creation application."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import gradio as gr


ROOT = Path(__file__).resolve().parent
SESSIONS_ROOT = ROOT / "work" / "gradio_sessions"

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".mpeg", ".mpga"}


def run_cli(command: list[str], timeout: int = 3600) -> tuple[int, str]:
    """Run an existing project CLI without using a shell."""

    result = subprocess.run(
        [sys.executable, *[str(arg) for arg in command]],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )

    output = result.stdout or ""
    if result.stderr:
        output += "\n" + result.stderr

    return result.returncode, output.strip()


def format_logs(logs: list[str]) -> str:
    return "\n\n".join(logs)


def validate_upload(
    uploaded_path: str | Path | None,
    allowed_extensions: set[str],
    label: str,
) -> Path:
    if not uploaded_path:
        raise ValueError(f"Please upload {label}.")

    path = Path(uploaded_path).expanduser().resolve()

    if not path.is_file():
        raise ValueError(f"{label} upload could not be found.")

    if path.suffix.lower() not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise ValueError(
            f"Unsupported {label} format: {path.suffix}. "
            f"Supported formats: {allowed}"
        )

    return path


def get_session_dir(state: dict[str, Any]) -> Path:
    """Resolve and restrict session paths to MathInk's workspace."""

    raw_path = state.get("session_dir")
    if not raw_path:
        raise ValueError("No active lesson. Upload a lesson and run AI analysis first.")

    session_dir = Path(raw_path).resolve()
    allowed_root = SESSIONS_ROOT.resolve()

    if not session_dir.is_relative_to(allowed_root):
        raise ValueError("Invalid lesson workspace.")

    if not session_dir.is_dir():
        raise ValueError("Lesson workspace no longer exists.")

    return session_dir


def session_file(
    state: dict[str, Any],
    key: str,
    label: str,
) -> Path:
    session_dir = get_session_dir(state)

    raw_path = state.get(key)
    if not raw_path:
        raise ValueError(f"Missing {label} path in the lesson workspace.")

    path = Path(raw_path).resolve()

    if not path.is_relative_to(session_dir):
        raise ValueError(f"Invalid {label} path.")

    if not path.is_file():
        raise ValueError(f"{label} file no longer exists: {path.name}")

    return path


def append_log(logs: list[str], title: str, output: str) -> None:
    logs.append(f"===== {title} =====\n{output or '(No console output)'}")


def analyse_lesson(
    image_upload: str | None,
    audio_upload: str | None,
    current_state: dict[str, Any] | None,
    progress=gr.Progress(),
):
    """Prepare the lesson, call Gemini, and run the initial quality checks."""

    state: dict[str, Any] = {}
    logs: list[str] = []

    try:
        image_source = validate_upload(
            image_upload, IMAGE_EXTENSIONS, "a background image"
        )
        audio_source = validate_upload(
            audio_upload, AUDIO_EXTENSIONS, "teacher audio"
        )

        progress(0.05, desc="Creating an isolated lesson workspace")

        session_id = uuid.uuid4().hex
        session_dir = SESSIONS_ROOT / session_id

        input_dir = session_dir / "input"
        analysis_dir = session_dir / "analysis"
        plans_dir = session_dir / "plans"
        reports_dir = session_dir / "reports"
        output_dir = session_dir / "output"

        for directory in (
            input_dir, analysis_dir, plans_dir, reports_dir, output_dir
        ):
            directory.mkdir(parents=True, exist_ok=True)

        image_path = input_dir / f"background{image_source.suffix.lower()}"
        audio_path = input_dir / f"teacher_audio{audio_source.suffix.lower()}"

        shutil.copy2(image_source, image_path)
        shutil.copy2(audio_source, audio_path)

        bundle_path = analysis_dir / "analysis_bundle.json"
        plan_path = plans_dir / "automatic_draft_mathink_plan.json"
        initial_report_path = reports_dir / "initial_quality_report.json"

        state = {
            "session_dir": str(session_dir),
            "image_path": str(image_path),
            "audio_path": str(audio_path),
            "bundle_path": str(bundle_path),
            "draft_plan_path": str(plan_path),
        }

        # Stage 1: OCR and speech recognition.
        progress(0.15, desc="Reading the slide and transcribing narration")

        rc, output = run_cli([
            "prepare_lesson.py",
            "--image", image_path,
            "--audio", audio_path,
            "--workdir", analysis_dir,
        ], timeout=3600)

        append_log(logs, "PREPARE LESSON", output)

        if rc != 0:
            raise RuntimeError("Lesson preparation failed. See the logs.")

        if not bundle_path.is_file():
            raise RuntimeError(
                f"Analysis bundle was not created at {bundle_path}."
            )

        # Stage 2: Gemini annotation planning.
        progress(0.55, desc="Generating annotation draft with Gemini")

        rc, output = run_cli([
            "generate_mathink_plan.py",
            "--bundle", bundle_path,
            "--output", plan_path,
        ], timeout=900)

        append_log(logs, "GEMINI ANNOTATION PLANNER", output)

        if rc != 0:
            raw_path = plan_path.with_name(
                plan_path.stem + ".raw_response.json"
            )
            detail = (
                f"\nRaw Gemini response: {raw_path}"
                if raw_path.exists() else ""
            )
            raise RuntimeError(
                "Annotation generation failed. "
                "The original image and audio are retained in the workspace."
                + detail
            )

        if not plan_path.is_file():
            raise RuntimeError("Gemini did not create the annotation plan.")

        # Stage 3: Initial quality checks.
        progress(0.82, desc="Validating the generated annotation plan")

        rc, output = run_cli([
            "quality_check.py",
            "--bundle", bundle_path,
            "--plan", plan_path,
            "--output", initial_report_path,
        ], timeout=180)

        append_log(logs, "INITIAL QUALITY CHECK", output)

        if rc != 0:
            raise RuntimeError(
                "The generated plan failed quality validation. See the logs."
            )

        plan_data = json.loads(plan_path.read_text(encoding="utf-8"))
        report = json.loads(initial_report_path.read_text(encoding="utf-8"))

        progress(1.0, desc="Lesson analysis completed")

        return (
            state,
            (
                "### Draft generated successfully\n"
                f"Events generated: **{len(plan_data['events'])}**\n\n"
                "Review the annotations and quality report before rendering."
            ),
            json.dumps(plan_data, indent=2, ensure_ascii=False),
            report,
            format_logs(logs),
        )

    except Exception as exc:
        progress(1.0, desc="Processing stopped")
        return (
            state,
            f"### Processing stopped\n\n{exc}",
            "",
            None,
            format_logs(logs),
        )


def prepare_reviewed_plan(
    state: dict[str, Any],
    plan_text: str,
) -> tuple[dict[str, Any], dict[str, Any], str, Path]:
    """Save edited JSON and rerun the independent quality checks."""

    session_dir = get_session_dir(state)
    bundle_path = session_file(state, "bundle_path", "Analysis bundle")

    if not plan_text or not plan_text.strip():
        raise ValueError("The annotation editor is empty.")

    try:
        plan_data = json.loads(plan_text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc

    if not isinstance(plan_data, dict) or not isinstance(
        plan_data.get("events"), list
    ):
        raise ValueError("The plan must be a JSON object containing an events array.")

    plans_dir = session_dir / "plans"
    reports_dir = session_dir / "reports"
    plans_dir.mkdir(exist_ok=True)
    reports_dir.mkdir(exist_ok=True)

    reviewed_path = plans_dir / "reviewed_mathink_plan.json"
    report_path = reports_dir / "reviewed_quality_report.json"

    report_path.unlink(missing_ok=True)

    reviewed_path.write_text(
        json.dumps(plan_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    rc, output = run_cli([
        "quality_check.py",
        "--bundle", bundle_path,
        "--plan", reviewed_path,
        "--output", report_path,
    ], timeout=180)

    if rc != 0:
        raise RuntimeError(
            "Reviewed plan failed validation.\n" + output
        )

    if not report_path.is_file():
        raise RuntimeError("Quality checker did not create its report.")

    report = json.loads(report_path.read_text(encoding="utf-8"))

    updated_state = dict(state)
    updated_state["reviewed_plan_path"] = str(reviewed_path)
    updated_state["reviewed_report_path"] = str(report_path)

    return updated_state, report, output, reviewed_path


def resume_existing_lesson(session_id: str):
    """Restore a previous lesson without rerunning OCR, ASR or Gemini."""

    try:
        session_id = (session_id or "").strip()

        if not re.fullmatch(r"[0-9a-f]{32}", session_id):
            raise ValueError("Enter a valid 32-character lesson session ID.")

        session_dir = (SESSIONS_ROOT / session_id).resolve()

        if not session_dir.is_relative_to(SESSIONS_ROOT.resolve()):
            raise ValueError("Invalid lesson workspace.")

        input_dir = session_dir / "input"
        analysis_dir = session_dir / "analysis"
        plans_dir = session_dir / "plans"
        reports_dir = session_dir / "reports"

        images = list(input_dir.glob("background.*"))
        audios = list(input_dir.glob("teacher_audio.*"))

        if len(images) != 1 or len(audios) != 1:
            raise ValueError("Lesson image or original audio is missing.")

        bundle_path = analysis_dir / "analysis_bundle.json"
        plan_path = plans_dir / "automatic_draft_mathink_plan.json"

        report_path = reports_dir / "recovered_quality_report.json"

        if not report_path.is_file():
            report_path = reports_dir / "initial_quality_report.json"

        for required in (bundle_path, plan_path):
            if not required.is_file():
                raise ValueError(f"Required lesson file is missing: {required.name}")

        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        report = None

        if report_path.is_file():
            report = json.loads(report_path.read_text(encoding="utf-8"))

        state = {
            "session_dir": str(session_dir),
            "image_path": str(images[0].resolve()),
            "audio_path": str(audios[0].resolve()),
            "bundle_path": str(bundle_path.resolve()),
            "draft_plan_path": str(plan_path.resolve()),
        }

        status = (
            "### Existing lesson restored successfully\n\n"
            f"Recovered **{len(plan.get('events', []))} annotation events**. "
            "No OCR, transcription or Gemini request was repeated.\n\n"
            "Review the plan before validating and rendering."
        )

        logs = (
            f"Resumed session: {session_id}\n"
            f"Workspace: {session_dir}\n"
            f"Plan: {plan_path}\n"
            f"Quality report: {report_path if report else 'Not available'}"
        )

        return (
            state,
            status,
            json.dumps(plan, indent=2, ensure_ascii=False),
            report,
            logs,
        )

    except Exception as exc:
        return (
            {},
            f"### Could not restore lesson\n\n{exc}",
            "",
            None,
            "",
        )


def validate_reviewed_plan(
    current_state: dict[str, Any] | None,
    plan_text: str,
):
    """Validate the teacher's edited annotation plan."""

    logs: list[str] = []
    report = None

    try:
        state, report, output, _ = prepare_reviewed_plan(
            dict(current_state or {}), plan_text
        )

        append_log(logs, "REVIEWED PLAN VALIDATION", output)

        coverage = report.get("teaching_coverage", {})
        numeric = report.get("numeric_evidence", {})

        status = (
            "### Reviewed plan passed structural and timing checks\n"
            f"- Potentially uncovered narration spans: "
            f"**{len(coverage.get('uncovered_spans', []))}**\n"
            f"- Numeric-evidence warnings: "
            f"**{len(numeric.get('findings', []))}**\n\n"
            "Advisory warnings are still visible in the report. "
            "Please inspect them before export."
        )

        return state, status, report, format_logs(logs)

    except Exception as exc:
        return (
            dict(current_state or {}),
            f"### Review validation failed\n\n{exc}",
            report,
            format_logs(logs),
        )


def render_lesson(
    current_state: dict[str, Any] | None,
    plan_text: str,
    teacher_approved: bool,
    progress=gr.Progress(),
):
    """Revalidate the current edited plan and render only after teacher approval."""

    state = dict(current_state or {})
    logs: list[str] = []
    report = None

    if not teacher_approved:
        return (
            state,
            "### Teacher confirmation required\n\n"
            "Review the annotation plan and enable the approval checkbox before export.",
            None,
            None,
            None,
            "",
        )

    try:
        progress(0.10, desc="Revalidating the teacher-reviewed plan")

        state, report, output, reviewed_path = prepare_reviewed_plan(
            state, plan_text
        )

        append_log(logs, "FINAL QUALITY CHECK", output)

        image_path = session_file(state, "image_path", "Background image")
        audio_path = session_file(state, "audio_path", "Original audio")

        session_dir = get_session_dir(state)
        output_dir = session_dir / "output"
        output_dir.mkdir(exist_ok=True)

        video_path = output_dir / "final_annotated_lesson.mp4"

        progress(0.25, desc="Rendering annotated video")

        rc, output = run_cli([
            "main.py",
            "--image", image_path,
            "--audio", audio_path,
            "--plan", reviewed_path,
            "--output", video_path,
        ], timeout=3600)

        append_log(logs, "VIDEO RENDERER", output)

        if rc != 0:
            raise RuntimeError("Video rendering failed. See the logs.")

        if not video_path.is_file() or video_path.stat().st_size == 0:
            raise RuntimeError("Renderer finished without creating a valid MP4.")

        state["rendered_video_path"] = str(video_path)

        progress(1.0, desc="Video export completed")

        return (
            state,
            "### Video rendered successfully\n\n"
            "The teacher-reviewed plan was revalidated and the original "
            "teacher audio was passed to the renderer unchanged.",
            report,
            str(video_path),
            str(video_path),
            format_logs(logs),
        )

    except Exception as exc:
        progress(1.0, desc="Rendering stopped")
        return (
            state,
            f"### Rendering stopped\n\n{exc}",
            report,
            None,
            None,
            format_logs(logs),
        )


# ------------------------------------------------------------
# Gradio interface
# ------------------------------------------------------------

with gr.Blocks(title="MathInk Studio") as demo:

    session_state = gr.State({})

    gr.Markdown(
        """
        # MathInk Studio

        ### Turn a teacher's explanation into an annotated lesson video.

        Upload a question slide and the original teacher narration.
        Review every AI-generated annotation before exporting your video.
        """
    )

    with gr.Tab("1. Create lesson"):

        with gr.Row():

            with gr.Column(scale=1):
                image_upload = gr.File(
                    label="Background question image",
                    file_types=[".png", ".jpg", ".jpeg"],
                    file_count="single",
                    type="filepath",
                )

            with gr.Column(scale=1):
                audio_upload = gr.File(
                    label="Original teacher narration",
                    file_types=[".mp3", ".wav", ".mpeg", ".mpga"],
                    file_count="single",
                    type="filepath",
                )

        analyze_button = gr.Button(
            "Analyze lesson and generate annotations",
            variant="primary",
        )

        process_status = gr.Markdown(
            "Upload both files and start AI analysis."
        )

        gr.Markdown(
            """
            **Processing pipeline:** OCR → Speech Recognition →
            Gemini Annotation Planning → Quality Checks.
            
            Your original audio is preserved. No audio enhancement is applied.
            """
        )

    with gr.Tab("2. Review and export"):

        with gr.Row():
            resume_session_id = gr.Textbox(
                label="Resume an existing lesson",
                value="189586b2fdf147aab98d718b4828d373",
                placeholder="Enter lesson session ID",
            )
            resume_button = gr.Button(
                "Load recovered lesson",
                variant="secondary",
            )

        gr.Markdown(
            """
            Edit the generated MathInk JSON below.

            You can modify expressions, source phrases, timestamps,
            coordinates and event order. You can also add or remove events.

            Keep the plan's existing structure and required fields.
            """
        )

        plan_editor = gr.Code(
            label="Editable annotation plan",
            language="json",
            interactive=True,
        )

        validate_button = gr.Button(
            "Validate reviewed annotations",
            variant="secondary",
        )

        review_status = gr.Markdown(
            "The generated plan will appear here after analysis."
        )

        quality_report = gr.JSON(
            label="Quality report",
        )

        teacher_approval = gr.Checkbox(
            label=(
                "I have reviewed the annotations and understand the "
                "remaining quality warnings."
            ),
            value=False,
        )

        render_button = gr.Button(
            "Render final lesson video",
            variant="primary",
        )

        rendered_video = gr.Video(
            label="Final annotated lesson",
            format="mp4",
        )

        download_video = gr.File(
            label="Download final MP4",
        )

    with gr.Accordion("Processing logs and diagnostics", open=False):
        log_output = gr.Textbox(
            label="Command output",
            lines=14,
            interactive=False,
        )

    resume_button.click(
        fn=resume_existing_lesson,
        inputs=[resume_session_id],
        outputs=[
            session_state,
            review_status,
            plan_editor,
            quality_report,
            log_output,
        ],
        api_visibility="private",
    )

    analyze_button.click(
        fn=analyse_lesson,
        inputs=[image_upload, audio_upload, session_state],
        outputs=[
            session_state,
            process_status,
            plan_editor,
            quality_report,
            log_output,
        ],
        api_visibility="private",
    )

    validate_button.click(
        fn=validate_reviewed_plan,
        inputs=[session_state, plan_editor],
        outputs=[
            session_state,
            review_status,
            quality_report,
            log_output,
        ],
        api_visibility="private",
    )

    render_button.click(
        fn=render_lesson,
        inputs=[session_state, plan_editor, teacher_approval],
        outputs=[
            session_state,
            review_status,
            quality_report,
            rendered_video,
            download_video,
            log_output,
        ],
        api_visibility="private",
    )


if __name__ == "__main__":
    SESSIONS_ROOT.mkdir(parents=True, exist_ok=True)

    # Keep expensive local ASR and video rendering jobs sequential.
    demo.queue(default_concurrency_limit=1)

    demo.launch(
        server_name="127.0.0.1",
        server_port=7860,
        inbrowser=True,
        share=False,
        allowed_paths=[str(SESSIONS_ROOT.resolve())],
        max_file_size="250mb",
        theme=gr.themes.Soft(),
    )
