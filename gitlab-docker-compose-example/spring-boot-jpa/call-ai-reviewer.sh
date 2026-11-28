#!/bin/bash

set -euo pipefail

CI_JOB_ID="${1:?CI_JOB_ID is required}"
CI_MERGE_REQUEST_TARGET_BRANCH_NAME="${2:?CI_MERGE_REQUEST_TARGET_BRANCH_NAME is required}"
CI_MERGE_REQUEST_IID="${3:?CI_MERGE_REQUEST_IID is required}"
GITLAB_AI_CODE_REVIEWER_TOKEN="${4:?GITLAB_AI_CODE_REVIEWER_TOKEN is required}"
CI_PROJECT_ID="${5:?CI_PROJECT_ID is required}"
CI_MERGE_REQUEST_SOURCE_BRANCH_NAME="${6:?CI_MERGE_REQUEST_SOURCE_BRANCH_NAME is required}"


JOB_DIR="/tmp/job-${CI_JOB_ID}"
OLLAMA_WORKSPACE_JOB="/var/ollama-workspace/job-"


get_changes_to_review(){
  echo "Getting latest changes from ${CI_MERGE_REQUEST_TARGET_BRANCH_NAME} branch"
  echo "Current source branch: ${CI_MERGE_REQUEST_SOURCE_BRANCH_NAME}"
  mkdir -p "${JOB_DIR}/code"

  git fetch origin "${CI_MERGE_REQUEST_TARGET_BRANCH_NAME}"
  DIFF_BASE="origin/${CI_MERGE_REQUEST_TARGET_BRANCH_NAME}...HEAD"
  git diff "${DIFF_BASE}" > "${JOB_DIR}/latest.patch"
  git diff --name-only --diff-filter=AM "${DIFF_BASE}" | xargs -r -I {} cp --parents {} "${JOB_DIR}/code/"


  podman cp "${JOB_DIR}" "ollama-code-reviewer:${OLLAMA_WORKSPACE_JOB}${CI_JOB_ID}"
}

call_ollama_code_reviewer(){

  echo "Executing code review python script from ollama-code-reviewer container"
  podman exec ollama-code-reviewer python3 /opt/ai-agent-code-reviewer/python-scripts/reviewer.py \
    --patch "${OLLAMA_WORKSPACE_JOB}${CI_JOB_ID}/latest.patch" \
    --source "${OLLAMA_WORKSPACE_JOB}${CI_JOB_ID}/code" \
    --output "${OLLAMA_WORKSPACE_JOB}${CI_JOB_ID}/review.md"

  podman cp "ollama-code-reviewer:${OLLAMA_WORKSPACE_JOB}${CI_JOB_ID}/review.md" "${JOB_DIR}/review.md" || true

}

create_merge_request_note(){
   echo "Attempting to create new merge request note"
  if [ -n "${CI_MERGE_REQUEST_IID}" ] && [ -n "${GITLAB_AI_CODE_REVIEWER_TOKEN}" ] && [ -s "${JOB_DIR}/review.md" ]; then

    local author="GITLAB_AI_CODE_REVIEWER_TOKEN"
    local notes_url="http://gitlab-server:8085/api/v4/projects/${CI_PROJECT_ID}/merge_requests/${CI_MERGE_REQUEST_IID}/notes"

    local note_id=$(curl -s --header "PRIVATE-TOKEN: ${GITLAB_AI_CODE_REVIEWER_TOKEN}" \
     "${notes_url}?sort=desc&order_by=created_at" | \
      jq -r --arg author "${author}" '[.[] | select(.system == false and .author.name == $author)][0].id // empty')

    local report_body=$(cat ${JOB_DIR}/review.md)
    local final_body=$(printf "%s\n\n---\n* Last automatic review in commit \`%s\`*" "${report_body}" "${CI_COMMIT_SHORT_SHA}")
    local payload=$(jq -n --arg body "${final_body}" '{body: $body}')

    if [ -n "${note_id}" ]; then
      echo "Deleting old note (note_id: ${note_id})..."
      curl -s --fail -X DELETE --header "PRIVATE-TOKEN: ${GITLAB_AI_CODE_REVIEWER_TOKEN}" \
        --header "Content-Type: application/json" \
        --data "${payload}" \
        "${notes_url}/${note_id}" > /dev/null
    fi
    echo "Creating note in MR.."
    curl -s --fail -X POST --header "PRIVATE-TOKEN: ${GITLAB_AI_CODE_REVIEWER_TOKEN}" \
      --header "Content-Type: application/json" \
      --data "${payload}" \
      "${notes_url}" > /dev/null
  else
    echo "No review.md file was generated"
  fi
}


clean_job_folder(){
  echo "Attempting to delete ${JOB_DIR} folder"
  rm -rf "${JOB_DIR}"
  podman exec ollama-code-reviewer rm -rf "${OLLAMA_WORKSPACE_JOB}$CI_JOB_ID" || true
   echo "Folder ${JOB_DIR} deleted"
}

get_changes_to_review;
call_ollama_code_reviewer;
create_merge_request_note;
clean_job_folder;