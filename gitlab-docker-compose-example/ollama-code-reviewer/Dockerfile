FROM ollama/ollama:0.33.2

ARG ARG_OPENGREP_VERSION
ARG ARG_CHECK_STYLE_JAR_FILE_PATH
ARG ARG_OLLAMA_MODEL

ENV OLLAMA_MODEL=${ARG_OLLAMA_MODEL}
ENV CHECK_STYLE_JAR_FILE_PATH=${ARG_CHECK_STYLE_JAR_FILE_PATH}


RUN apt-get update && \
    apt-get install -y --no-install-recommends python3-requests python3-venv curl \
    default-jre-headless && \
    apt-get clean && \
    curl -fsSL https://raw.githubusercontent.com/opengrep/opengrep/main/install.sh | bash -s -- -v ${ARG_OPENGREP_VERSION}  && \
    ln -s /root/.opengrep/cli/${ARG_OPENGREP_VERSION}/opengrep /usr/local/bin/opengrep && \
    rm -rf /var/lib/apt/lists/*



RUN echo "Downloading checkstyle-14.4.0-all.jar"
RUN mkdir -p /opt/tools && \
curl -fsSL https://github.com/checkstyle/checkstyle/releases/download/checkstyle-14.4.0/checkstyle-14.4.0-all.jar -o ${ARG_CHECK_STYLE_JAR_FILE_PATH}

RUN echo "************ opengrep version: " && \
    opengrep --version

RUN ollama serve & \
    SERVER_PID=$! && \
    until ollama list > /dev/null 2>&1; do sleep 1; done && \
    ollama pull ${ARG_OLLAMA_MODEL} && \
    kill $SERVER_PID

ENTRYPOINT ["ollama", "serve"]