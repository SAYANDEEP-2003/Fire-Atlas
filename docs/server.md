# The public server

One small Ubuntu server runs everything. `server/setup.sh` sets it up, and `server/azure-template.json` is the form in which Azure makes it.

```mermaid
flowchart LR
    V["Visitors"] -- "https" --> C["Caddy"]
    C --> W["Website<br/>may only read"]
    C --> O["Weather and news<br/>may only go out"]
    W --> P[("PostgreSQL")]
    W --> R[("Redis")]
    I["Import<br/>knows the NASA key"] --> P
    N["NASA FIRMS"] --> I
```

## What protects it

| Danger | What stands in its way |
|---|---|
| Changing data from outside | The website only answers `GET`. The addresses that import do not exist there, and there is no admin page |
| Breaking into the database | PostgreSQL and Redis have no network address, only a socket on the server itself |
| Stealing a database password | There is none. PostgreSQL knows each part of the program by the user that it runs as |
| A mistake in the website | Its database user can only read, and is no administrator. The process sees no other files, cannot write, and cannot reach the internet |
| Stealing the NASA key | It is in one file that only root can read, and only the import gets it. Logs and errors blank it out |
| Too many requests | An allowance for each visitor, a limit on what one question may read, and 15 seconds for a question to the database |
| Listening in or posing as the site | https only, and only the site's own name is answered |
| Other websites using the browser of a visitor | A strict list of what the page may load, no framing, no answers for other sites |
| Known weaknesses | Exact versions with fingerprints for every Python package, and automatic security updates for the system |
| Losing the data | A backup every Sunday on the same server. The record can also be loaded from NASA again |

The tests in `backend/tests/test_security.py` attack a private copy of the website the way a stranger would.

## Set it up

The form asks for NASA's map key in a hidden field. Azure hands it to the server encrypted, and the script that carries it is deleted when it has run.

After that the server works by itself:

- it loads the record, newest first, and shows how far it is at `/progress`;
- it looks for new NASA data every three hours;
- it takes every push to `main` within ten minutes, and goes back to the version before if the new one does not start.

## Look after it

In the Azure portal, open the server and choose **Run command**. Remote login is closed.

```bash
journalctl -u fireatlas-import -n 30          # what the import is doing
systemctl status fireatlas-web                # is the website running?
cat /var/log/fireatlas-setup.log              # how the set-up went
```

To change the key, write it into `/etc/fireatlas/import.env` and run `systemctl restart fireatlas-import`.

To bring back a backup into an empty database:

```bash
systemctl stop fireatlas-web fireatlas-import
runuser -u postgres -- pg_restore --clean --if-exists -d fireatlas /var/backups/fireatlas/fireatlas.dump
systemctl start fireatlas-web fireatlas-import
```
