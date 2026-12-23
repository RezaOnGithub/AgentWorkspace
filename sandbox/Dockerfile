# syntax=docker/dockerfile:1
#
# Agent sandbox. Targets:
#   dev     CLI tools, C/C++, Rust, Go, uv, Node, Java, TeX Live, headless browser (no Blender)
#   cpu     dev + Blender + virtual display + Mesa       (software rendering)
#   intel   cpu + Intel compute runtime for Cycles oneAPI
#   nvidia  cpu + NVIDIA settings; the driver itself is injected at run time
#   claude  any of the above (SANDBOX_BASE) + Claude Code, booting into Remote Control,
#           with the Claude Code configuration of the repository this folder is in
#
# Everything needs that repository as the build context "agent-workspace": the packages to install
# are listed in its env-doctor skill. compose passes it; by hand:
#   docker build --target cpu --build-context agent-workspace=.. .
#
# x86-64 only: blender.org publishes no arm64 Linux build.

ARG UBUNTU_IMAGE=ubuntu:26.04
ARG UV_VERSION=0.14.0
ARG SANDBOX_BASE=cpu

# ---------------------------------------------------------------- downloads
# Separate stages, so BuildKit fetches them in parallel and a version bump
# invalidates only its own layer. Archives are checked against a pinned checksum.
FROM ${UBUNTU_IMAGE} AS fetch
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl libatomic1 xz-utils \
 && rm -rf /var/lib/apt/lists/*
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]

FROM fetch AS node
ARG NODE_VERSION=26.15.1
ARG NODE_SHA256=382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae
RUN curl -fsSLo /tmp/node.tar.xz "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
 && echo "${NODE_SHA256}  /tmp/node.tar.xz" | sha256sum -c - \
 && mkdir /opt/node && tar -xJf /tmp/node.tar.xz -C /opt/node --strip-components=1 --no-same-owner \
 && PATH="/opt/node/bin:$PATH" npm install -g --no-fund --no-audit pnpm

FROM fetch AS rust
ARG RUSTUP_VERSION=1.29.4
ARG RUSTUP_SHA256=dd881cd289f588cae10e098b675fe77e2dc66cba7246a2ef2381f33a0f363c13
ARG RUST_VERSION=1.100.1
ENV RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo
RUN curl -fsSLo /tmp/rustup-init "https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/x86_64-unknown-linux-gnu/rustup-init" \
 && echo "${RUSTUP_SHA256}  /tmp/rustup-init" | sha256sum -c - \
 && chmod +x /tmp/rustup-init \
 && /tmp/rustup-init -y --no-modify-path --profile default --default-toolchain "${RUST_VERSION}" \
      -c rust-src -c rust-analyzer -c llvm-tools

FROM fetch AS go
ARG GO_VERSION=1.27.5
ARG GO_SHA256=174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91
ARG GOLANGCI_VERSION=2.16.0
ARG GOLANGCI_SHA256=9bb2f6f4a1d527a30f4dbf185efcb6435e86578f3bef62eb0a476467ca15e758
ARG GOPLS_VERSION=0.25.0
RUN curl -fsSLo /tmp/go.tar.gz "https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz" \
 && echo "${GO_SHA256}  /tmp/go.tar.gz" | sha256sum -c - \
 && tar -xzf /tmp/go.tar.gz -C /opt --no-same-owner \
 && curl -fsSLo /tmp/lint.tar.gz "https://github.com/golangci/golangci-lint/releases/download/v${GOLANGCI_VERSION}/golangci-lint-${GOLANGCI_VERSION}-linux-amd64.tar.gz" \
 && echo "${GOLANGCI_SHA256}  /tmp/lint.tar.gz" | sha256sum -c - \
 && tar -xzf /tmp/lint.tar.gz -C /opt/go/bin --strip-components=1 --no-same-owner --wildcards '*/golangci-lint' \
 && GOBIN=/opt/go/bin CGO_ENABLED=0 /opt/go/bin/go install "golang.org/x/tools/gopls@v${GOPLS_VERSION}"

FROM fetch AS typst
ARG TYPST_VERSION=0.15.1
ARG TYPST_SHA256=a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c
RUN curl -fsSLo /tmp/typst.tar.xz "https://github.com/typst/typst/releases/download/v${TYPST_VERSION}/typst-x86_64-unknown-linux-musl.tar.xz" \
 && echo "${TYPST_SHA256}  /tmp/typst.tar.xz" | sha256sum -c - \
 && tar -xJf /tmp/typst.tar.xz -C /opt --strip-components=1 --no-same-owner --wildcards '*/typst'

FROM fetch AS blender-dl
ARG BLENDER_VERSION=5.3.1
ARG BLENDER_SHA256=32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe
RUN curl -fsSLo /tmp/blender.tar.xz "https://download.blender.org/release/Blender${BLENDER_VERSION%.*}/blender-${BLENDER_VERSION}-linux-x64.tar.xz" \
 && echo "${BLENDER_SHA256}  /tmp/blender.tar.xz" | sha256sum -c - \
 && mkdir /opt/blender && tar -xJf /tmp/blender.tar.xz -C /opt/blender --strip-components=1 --no-same-owner

# This repository's Claude Code configuration as plain files, rendered by chezmoi from its sources.
FROM fetch AS agent-config
ARG CHEZMOI_VERSION=2.75.0
ARG CHEZMOI_SHA256=939c4014ba174d7cc8af9080d6f140746454775605fab551badf2877fc09e98a
RUN curl -fsSLo /usr/local/bin/chezmoi "https://github.com/twpayne/chezmoi/releases/download/v${CHEZMOI_VERSION}/chezmoi-linux-amd64" \
 && echo "${CHEZMOI_SHA256}  /usr/local/bin/chezmoi" | sha256sum -c - \
 && chmod +x /usr/local/bin/chezmoi \
 && apt-get update && apt-get install -y --no-install-recommends jq && rm -rf /var/lib/apt/lists/*
COPY --from=agent-workspace dot_claude /src/dot_claude
COPY --from=agent-workspace dot_config/git /src/dot_config/git
# Remote Control refuses to start while any of these three is set, whatever the value, and the
# repository's settings.json sets the first. The telemetry switches it also sets are no obstacle.
RUN set -eu; mkdir -p /out/home; chezmoi --source /src --destination /out/home apply; cd /out/home; \
    jq 'del(.env[("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", "CLAUDE_CODE_DISABLE_FEATURE_FLAGS", "DISABLE_GROWTHBOOK")])' \
      .claude/settings.json >/tmp/settings.json; \
    cat /tmp/settings.json >.claude/settings.json; \
    find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum >/out/version

FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# ---------------------------------------------------------------- dev
FROM ${UBUNTU_IMAGE} AS dev
ENV DEBIAN_FRONTEND=noninteractive
# What to install is in env-doctor's list, shared with the cloud setup and with ordinary machines.
COPY --from=agent-workspace --chmod=0755 dot_claude/skills/env-doctor/scripts/executable_env-doctor /usr/local/share/env-doctor/scripts/env-doctor
COPY --from=agent-workspace dot_claude/skills/env-doctor/sets.txt /usr/local/share/env-doctor/sets.txt
RUN set -eu; ln -s /usr/local/share/env-doctor/scripts/env-doctor /usr/local/bin/env-doctor; \
    packages="$(env-doctor --packages base extras cpp headers python java docs tex web)"; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      bash-completion ca-certificates libatomic1 locales tokei tzdata ${packages}; \
    rm -rf /var/lib/apt/lists/*; \
    ln -s /usr/bin/fdfind /usr/local/bin/fd; ln -s /usr/bin/batcat /usr/local/bin/bat; \
    locale-gen en_US.UTF-8

# Volumes take over the owner of the folder they are first mounted on, here and for ~/.claude below.
ARG AGENT_UID=1000
ARG AGENT_GID=1000
RUN if id ubuntu >/dev/null 2>&1; then userdel -r ubuntu 2>/dev/null; fi \
 && (getent group "${AGENT_GID}" >/dev/null || groupadd -g "${AGENT_GID}" agent) \
 && useradd -m -u "${AGENT_UID}" -g "${AGENT_GID}" -s /bin/bash agent \
 && install -d -o "${AGENT_UID}" -g "${AGENT_GID}" /workspace

COPY --from=uv /uv /uvx /usr/local/bin/
COPY --from=node /opt/node /opt/node
COPY --from=go /opt/go /opt/go
COPY --from=typst /opt/typst /usr/local/bin/typst
# The agent owns the toolchains, so `rustup toolchain install nightly` works.
COPY --from=rust --chown=${AGENT_UID}:${AGENT_GID} /opt/rustup /opt/rustup
COPY --from=rust --chown=${AGENT_UID}:${AGENT_GID} /opt/cargo/bin /opt/cargo/bin

# `cargo install` and `npm install -g` write under $HOME, which compose keeps in a volume.
ENV LANG=en_US.UTF-8 \
    RUSTUP_HOME=/opt/rustup \
    CARGO_HOME=/home/agent/.cargo \
    NPM_CONFIG_PREFIX=/home/agent/.npm-global \
    UV_LINK_MODE=copy \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    PATH=/home/agent/.local/bin:/home/agent/.cargo/bin:/home/agent/.npm-global/bin:/home/agent/go/bin:/opt/cargo/bin:/opt/node/bin:/opt/go/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# Optional extra npm CLIs, space-separated. Claude Code has its own target, below.
ARG AGENT_NPM_PACKAGES=""
RUN if [ -n "${AGENT_NPM_PACKAGES}" ]; then \
      NPM_CONFIG_PREFIX=/opt/node npm install -g --no-fund --no-audit ${AGENT_NPM_PACKAGES}; fi

# For the playwright-screenshot skill. The agent owns the folder, so projects can add browsers.
RUN install -d -o "${AGENT_UID}" -g "${AGENT_GID}" /opt/ms-playwright
USER agent
ARG PLAYWRIGHT_VERSION=1.64.1
RUN uvx --no-cache "playwright@${PLAYWRIGHT_VERSION}" install chromium-headless-shell
# The build fails here if anything on the list is missing after all.
RUN env-doctor base extras cpp headers python node rust go java docs tex web
WORKDIR /workspace
CMD ["bash"]

# ---------------------------------------------------------------- cpu
FROM dev AS cpu
USER root
# On top of the list: a headless Sway and Xwayland, for a display that can use the GPU.
RUN set -eu; packages="$(env-doctor --packages gui blender graphics)"; \
    apt-get update; \
    apt-get install -y --no-install-recommends fonts-noto-color-emoji sway xwayland ${packages}; \
    rm -rf /var/lib/apt/lists/*
COPY --from=blender-dl /opt/blender /opt/blender
# pytest in Blender's own Python, for testing add-ons with `blender -b --python`.
RUN uv pip install --no-cache --break-system-packages --python "$(echo /opt/blender/*/python/bin/python3.*)" pytest
COPY --chmod=0755 bin/ /usr/local/bin/
COPY openbox-rc.xml /etc/agent-sandbox/openbox-rc.xml
# X servers started by a normal user cannot create this directory themselves.
RUN install -d -m 1777 /tmp/.X11-unix
# Read by the `blender` wrapper. OpenGL on purpose: see README.md.
ENV BLENDER_GPU_BACKEND=opengl EXPECT_GPU=none
USER agent
RUN env-doctor gui blender graphics

# ---------------------------------------------------------------- intel
FROM cpu AS intel
USER root
# Blender's Linux build rejects compute-runtime builds below MIN_NEO_BUILD
# (5.3.1: 37435, in intern/cycles/device/oneapi/device_impl.cpp). Ubuntu 26.04
# ships 37020, so use the PPA that Intel documents. Check the number again
# whenever you change BLENDER_VERSION.
ARG MIN_NEO_BUILD=37435
ARG INTEL_PPA_KEY=0C0E6AF955CE463C03FC51574D098D70AFBE5E1F
RUN set -eu; . /etc/os-release; \
    key=/etc/apt/keyrings/intel-graphics.asc; \
    curl -fsSLo "$key" "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x${INTEL_PPA_KEY}"; \
    gpg --show-keys --with-colons "$key" | grep -q "^fpr:.*:${INTEL_PPA_KEY}:"; \
    echo "deb [signed-by=$key] https://ppa.launchpadcontent.net/kobuk-team/intel-graphics/ubuntu ${VERSION_CODENAME} main" \
      > /etc/apt/sources.list.d/intel-graphics.list; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      libze-intel-gpu1 libze1 libze-intel-gpu-raytracing intel-opencl-icd clinfo \
      intel-media-va-driver-non-free vainfo; \
    rm -rf /var/lib/apt/lists/*; \
    build="$(dpkg-query -W -f='${Version}' libze-intel-gpu1 | cut -d. -f3)"; \
    echo "compute-runtime build ${build}, Blender needs ${MIN_NEO_BUILD}"; \
    test "${build}" -ge "${MIN_NEO_BUILD}"
ENV EXPECT_GPU=intel
USER agent

# ---------------------------------------------------------------- nvidia
FROM cpu AS nvidia
# No driver packages here: user-space libraries must match the host's kernel
# module, so the NVIDIA Container Toolkit mounts them when the container starts.
# This variable matters for `--gpus all`; it replaces the default (compute,utility).
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics,display,video EXPECT_GPU=nvidia

# ---------------------------------------------------------------- claude
FROM ${SANDBOX_BASE} AS claude
USER root
# Anthropic's signed apt repository: "stable" is about a week behind "latest". Packages from
# it do not update themselves; change CLAUDE_CODE_REFRESH to any new value to fetch again.
# The agents in the configuration name Opus 5.6 and Sonnet 5.6, which 2.1.354 introduced. "stable"
# was still at 2.1.352 on 2026-12-23.
ARG CLAUDE_CODE_CHANNEL=latest
ARG MIN_CLAUDE_CODE=2.1.354
ARG CLAUDE_CODE_REFRESH=""
ARG CLAUDE_CODE_KEY=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
RUN set -eu; \
    key=/etc/apt/keyrings/claude-code.asc; \
    curl -fsSLo "$key" https://downloads.claude.ai/keys/claude-code.asc; \
    gpg --show-keys --with-colons "$key" | grep -q "^fpr:.*:${CLAUDE_CODE_KEY}:"; \
    echo "deb [signed-by=$key] https://downloads.claude.ai/claude-code/apt/${CLAUDE_CODE_CHANNEL} ${CLAUDE_CODE_CHANNEL} main" \
      > /etc/apt/sources.list.d/claude-code.list; \
    apt-get update; \
    apt-get install -y --no-install-recommends claude-code; \
    rm -rf /var/lib/apt/lists/*; \
    version="$(dpkg-query -W -f='${Version}' claude-code)"; \
    echo "Claude Code ${version}, the configuration needs ${MIN_CLAUDE_CODE}"; \
    dpkg --compare-versions "${version}" ge "${MIN_CLAUDE_CODE}"
COPY --chmod=0755 claude/claude-boot claude/claude-config /usr/local/bin/
# Instructions every session in the container reads: what the sandbox has and how to drive it.
COPY claude/CLAUDE.md /etc/claude-code/CLAUDE.md
# Sign-in, settings, history and (because CLAUDE_CONFIG_DIR is set) .claude.json live here, and
# compose mounts a volume on it. It must exist with the right owner for a new volume to copy.
RUN install -d -m 0700 -o agent -g "$(id -g agent)" /home/agent/.claude
ENV CLAUDE_CONFIG_DIR=/home/agent/.claude
# Last, so that a changed configuration does not install Claude Code again.
COPY --from=agent-config /out /usr/local/share/agent-config
USER agent
ENTRYPOINT ["claude-config"]
CMD ["claude-boot"]
