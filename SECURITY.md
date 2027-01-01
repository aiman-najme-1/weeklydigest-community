# Security policy

## Report a problem privately

If GitHub private vulnerability reporting is enabled for this repository, open the repository's **Security** tab and choose **Report a vulnerability**. If the option is unavailable, use a private contact method explicitly listed by the maintainer. If no private channel is listed, request one in a public issue without describing the vulnerability.

Include the WeeklyDigest version, operating system, Python version, expected behavior, observed impact and a minimal reproduction using synthetic data. Remove credentials, private URLs, identifying paths and personal reading history. Keep sensitive details, cache files, exports and unredacted screenshots out of public issues and pull requests.

## Intended use

Run WeeklyDigest through its CLI on a computer you trust. It listens on the IPv4 loopback address `127.0.0.1` and accepts the hostnames `127.0.0.1` and `localhost`. Keep it off public interfaces, tunnels, shared servers and reverse proxies.

The reader has no account system or authentication. Local programs and other users who can reach the same loopback port may be able to request a digest. The custom request header and browser origin checks help limit unwanted browser requests. They cannot identify a trusted user or protect against an untrusted local process.

## Feed and browser boundaries

- Choose trusted public HTTPS feeds in your local [source list](docs/sources.md). Never include passwords, signed URLs or access tokens. Live reading shares your network address and requested feed path with the publisher. DNS lookups can reveal feed hostnames to your resolver.
- The downloader restricts connections to public addresses on port 443, verifies TLS certificates and refuses redirects. The parser limits response size and XML structure. These checks do not establish the accuracy or trustworthiness of publisher content.
- Treat article links as external destinations. Opening a link takes your browser outside the local reader and may contact another site. Use `--offline` to disable feed requests. This option does not control browser navigation.
- Use a private browser profile and a cache location accessible only to you. The application adds no encryption to its SQLite cache, browser storage or Markdown downloads. Saved article snapshots can include titles, summaries and URLs. Review downloads before sharing.

See [local data and cache behavior](docs/architecture.md) for storage locations, retention limits and cleanup.
