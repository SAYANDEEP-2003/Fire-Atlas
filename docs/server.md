# The public server

The pages stand on Vercel. One small Ubuntu server on Azure holds the data and answers their questions. `server/setup.sh` sets it up, and `server/azure-template.json` is the form in which Azure makes it.

```mermaid
flowchart LR
    V["Visitors"] -- "pages" --> X["Vercel"]
    V -- "questions" --> C["Caddy"]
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
| Changing data from outside | The website only answers `GET`, except for a question to the assistant, which changes nothing. The addresses that import do not exist there, and there is no admin page |
| Breaking into the database | PostgreSQL and Redis have no network address, only a socket on the server itself |
| Stealing a database password | There is none. PostgreSQL knows each part of the program by the user that it runs as |
| A mistake in the website | Its database user can only read, and is no administrator. The process sees no other files, cannot write, and cannot reach the internet |
| Stealing the NASA key | It is in one file that only root can read, and only the import gets it. Logs and errors blank it out |
| Stealing the Groq key, or using it up | It is in one file that only root can read, and only the part that knows no database gets it. Questions are taken from our own pages alone, up to 40 KB, twelve at once and then one every 45 seconds for each visitor. On Groq's free tier nothing can be charged |
| Too many requests from one visitor | An allowance that fills up again by itself, a limit on what one question may read, and 15 seconds for a question to the database |
| Very many visitors at once | Four questions are worked out at a time and forty wait in line. The same question is worked out once for everybody. One report is drawn at a time, and two long files are sent. Whoever does not fit is told when to come back, and the page does so by itself |
| A full disk | The import stops while 3 GB are still free, and the website goes on |
| Listening in or posing as the site | https only, and only the site's own name is answered |
| Other websites using the browser of a visitor | A strict list of what the page may load, no framing, and answers only for pages at the site's own name and at its one address on Vercel |
| A news page that leads inside | The part that opens news pages checks that each address is on the public internet, connects to exactly that address, checks again after every forwarding, and takes plain text only. It cannot reach the database or Redis |
| Known weaknesses | Exact versions with fingerprints for every Python package, and automatic security updates for the system. The PDF library brings Pillow along, which has an open weakness in reading damaged pictures. Fire Atlas never reads a picture |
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

To change NASA's key, write it into `/etc/fireatlas/import.env` and run `systemctl restart fireatlas-import`.

### The optional keys

Open the form again in Azure, fill in only what changes, and leave NASA's key empty. The server then takes the new key and starts the website again. The import goes on undisturbed.

- **MapTiler's key** gives sharper satellite pictures. It is not a secret, because every visitor's browser uses it. Allow it in MapTiler only for the addresses of the website. The server keeps it in `/etc/fireatlas/maps.env`.
- **Groq's key** adds the assistant to the page of a day. Make it at [console.groq.com/keys](https://console.groq.com/keys) and paste it into the hidden field. The server keeps it in `/etc/fireatlas/chat.env`, takes the newest version of the app, and opens the way for questions. Groq gets the question, the last two answers and the figures on the page, and nothing about the visitor.
- **Without a translator,** the model behind Groq's key also puts headlines into English.
- **Translate news** makes a free Azure Translator (tier F0) and hands its key to the part that fetches the news, in `/etc/fireatlas/translate.env`. It translates 2 million characters a month, then stops until the next month, and costs nothing.

### The pages on Vercel

Import the repository under the name `fire-atlas`. `vercel.json` holds the settings, so there is nothing to fill in and no key to give. Vercel then gives it an address that begins with `fire-atlas`. This one is <https://fire-atlas-chi.vercel.app>. The server answers pages at exactly this address, because anybody can open a project with a similar name there. For another address, write `PAGES_ORIGIN=https://...` into `/etc/fireatlas/web.env` and start the website again.

To bring back a backup into an empty database:

```bash
systemctl stop fireatlas-web fireatlas-import
runuser -u postgres -- pg_restore --clean --if-exists -d fireatlas /var/backups/fireatlas/fireatlas.dump
systemctl start fireatlas-web fireatlas-import
```
