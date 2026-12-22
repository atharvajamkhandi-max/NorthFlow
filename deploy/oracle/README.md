# North Flow on Oracle A1

Use a dedicated Ubuntu VM with 2 OCPUs and 12 GB RAM only if the Oracle console confirms Always Free eligibility and no payable charges. Check existing tenancy usage and disk allocation. Leave the Streamlit Cloud app in place for rollback.

Install Docker Engine, Git, curl and util-linux. Use a dedicated checkout with a read-only GitHub deploy key if private. Docker access confers host-level privileges. Only trusted maintainers should be able to merge to main.

Run from the repository root with Docker access.

    bash deploy/oracle/refresh.sh

The script builds from tracked main files only, runs the stock desk smoke test and binds to loopback. Never expose 8501 directly. Test through an SSH tunnel before switching traffic. For a public hostname use a TLS proxy such as Caddy with this configuration, DNS pointed to the VM, and ports 80/443 permitted. Restrict SSH to your admin IP.

    your-host.example {
        reverse_proxy 127.0.0.1:8501
    }

For automatic refresh install this crontab entry under the dedicated deployment account, adjusting the absolute path.

    */15 * * * * /bin/bash /opt/NorthFlow/deploy/oracle/refresh.sh >> "$HOME/northflow-refresh.log" 2>&1

The existing GitHub pipeline remains the data publisher. Each new main revision triggers a rebuild at the next check and restarts sessions. The checkout itself stays pinned, so review changes to this updater before updating the local checkout. Monitor build cache and log disk usage. Runtime writes inside the container are disposable. Do not use this service as a primary database writer.

Before cutover export browser watchlists, alerts and saved scans on the old origin. Reimport or recreate on the new origin. Verify latest session, price counts, index strip, login/access expectations, chart rendering, radar, exports, and refresh after the next GitHub update. Keep the prior URL available during testing.
