#!/usr/bin/env python3
import os
import sys
import json
import subprocess
import xml.etree.ElementTree as ET
import requests
import argparse

OLLAMA_URL =  "http://ollama-code-reviewer:11434/api/chat"
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
CHECKSTYLE_JAR = os.getenv("CHECK_STYLE_JAR_FILE_PATH","/opt/tools/checkstyle-14.4.0-all.jar")


def run_opengrep(code_path):
    code_path_with_suffix = code_path + "/*"
    print(f"Running opengrep SAST scan on {code_path_with_suffix}...", flush=True)

    cmd = [
        "opengrep", "scan",
        "--config", "/opt/ai-agent-code-reviewer/python-scripts/java-opengrep-rules.yaml",
        "--json", "--quiet", code_path_with_suffix
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(res.stdout)
        findings = [
            {
                "rule": r["check_id"],
                "file": r["path"],
                "line": r["start"]["line"],
                "message": r["extra"]["message"],
                "severity": r["extra"]["severity"],
                "metadata": r["extra"]["metadata"]
            }
            for r in data.get("results", [])
        ]
        return json.dumps(findings, indent=2) if findings else "No security findings detected."
    except Exception as e:
        return f"Error running opengrep: {str(e)}"


def run_checkstyle(code_path):
    print(f"Running Checkstyle (Google Java Style) on {code_path}...", flush=True)
    if not os.path.exists(CHECKSTYLE_JAR):
        return f"Checkstyle JAR not found at {CHECKSTYLE_JAR}."

    cmd = [
        "java", "-jar", CHECKSTYLE_JAR,
        "-c", "/google_checks.xml",
        "-f", "xml",
        code_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        root = ET.fromstring(res.stdout)
        violations = []
        for file_elem in root.findall("file"):
            file_name = file_elem.get("name")
            for err in file_elem.findall("error"):
                violations.append({
                    "file": os.path.basename(file_name),
                    "line": err.get("line"),
                    "severity": err.get("severity"),
                    "message": err.get("message"),
                    "rule": err.get("source", "").split(".")[-1]
                })
        return json.dumps(violations, indent=2) if violations else "No Google Java Style violations detected."
    except Exception as e:
        return f"Error parsing Checkstyle output: {str(e)} | Raw stderr: {res.stderr}"


def main():

    parser = argparse.ArgumentParser(
        description="AI-powered Code Reviewer"
    )

    parser.add_argument("--patch", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    if len(sys.argv) < 4:
        print("Usage: reviewer.py <patch_file> <code_path> <output_md>")
        sys.exit(1)
    patch_file = args.patch
    code_path = args.source
    output_md = args.output

    with open(patch_file, "r", encoding="utf-8", errors="ignore") as f:
        patch_content = f.read()

    opengrep_output = run_opengrep(code_path)
    checkstyle_output = run_checkstyle(code_path)

    system_prompt = (
        "You are a Senior Java Code Reviewer specializing in application security, Google Java Style Guide, and code quality. "
        "Review the provided Git Patch alongside the automated Opengrep and Checkstyle outputs. "
        "Focus on findings relevant to the modified lines, filter out obvious false positives, and suggest concrete code fixes.\n"
        "Respond in English using clear Markdown formatting with these exact sections:\n"
        "### AI Java Code Review (Ollama + Opengrep + Checkstyle)\n"
        "- **Change Summary**\n"
        "- **Security Findings (Opengrep)**: For this one include the following info: * An code example of how can be fixed, include the cwe information from the metadata field from opengrep response, include the reference mentioned in the opengrep response(metadata.references field) \n"
        "- **Google Java Style Violations (Checkstyle)**\n"
        "- **Code Quality & Suggestions**"
    )

    user_content = (
        f"### Git Patch\n```diff\n{patch_content[:12000]}\n```\n\n"
        f"### Opengrep SAST Results\n```json\n{opengrep_output[:6000]}\n```\n\n"
        f"### Checkstyle Results\n```json\n{checkstyle_output[:6000]}\n```"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]

    payload_options = {
        "num_ctx": 8192,
        "temperature": 0.2
    }

    print(f"Generating code review with {MODEL}...", flush=True)
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": messages,
                "options": payload_options,
                "stream": False
            },
            timeout=180
        )
        response.raise_for_status()
        resp = response.json()
    except requests.RequestException as e:
        print(f"HTTP/Connection error calling Ollama: {e}")
        sys.exit(1)

    if "error" in resp:
        print(f"Ollama error: {resp['error']}")
        sys.exit(1)

    final_result = resp["message"]["content"]

    with open(output_md, "w", encoding="utf-8") as f:
        f.write(final_result)

    print(f"Review successfully written to {output_md}", flush=True)


if __name__ == "__main__":
    main()
