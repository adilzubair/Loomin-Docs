# Offline Docker RPM Staging

Place the RHEL 9 compatible Docker Engine and Docker Compose RPMs in this directory before generating the final bootstrap archive.

Suggested contents:

- `containerd.io-*.rpm`
- `docker-ce-*.rpm`
- `docker-ce-cli-*.rpm`
- `docker-buildx-plugin-*.rpm`
- `docker-compose-plugin-*.rpm`

After copying the RPMs, generate `CHECKSUMS.sha256` with:

```bash
cd deploy/assets/rhel9-rpms
sha256sum *.rpm > CHECKSUMS.sha256
```
