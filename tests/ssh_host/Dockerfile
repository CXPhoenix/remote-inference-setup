# 測試用的 Remote Host：真正的 sshd，僅允許金鑰登入。
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-server python3 python3-venv util-linux curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /run/sshd \
    && ssh-keygen -A \
    && useradd --create-home --shell /bin/bash --uid 1001 student \
    && printf '%s\n' \
        'PermitRootLogin prohibit-password' \
        'PasswordAuthentication no' \
        'KbdInteractiveAuthentication no' \
        > /etc/ssh/sshd_config.d/10-risu-test.conf

EXPOSE 22
CMD ["/usr/sbin/sshd", "-D", "-e"]
