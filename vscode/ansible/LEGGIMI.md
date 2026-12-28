# Parquet Edit nel code-server di Open OnDemand, per tutti gli utenti

*English below.*

Un ruolo Ansible autonomo: contiene già il plugin e prepara il Python che gli serve. Non cambia il portale, l'app Code Server di Open OnDemand né le impostazioni degli utenti.

## Uso

Copia la cartella `parquet_edit_checks` tra i vostri ruoli e aggiungi al playbook, **dopo** l'installazione di code-server:

```yaml
- hosts: compute            # i nodi su cui gira code-server, non il portale
  become: true
  roles:
    - parquet_edit_checks
```

Oppure, senza toccare i playbook, dalla cartella di questo file:

```
ansible-playbook -i INVENTARIO install-parquet-edit.yml -e nodi=compute
```

Le sessioni aperte dopo l'installazione hanno il plugin. Quelle già aperte vanno chiuse e riaperte.

## Che cosa fa su ogni nodo

- copia il plugin in `<code-server>/lib/vscode/extensions/tangrampage.chat-dataset-checks`: code-server lo mostra a tutti come estensione inclusa;
- crea `/opt/parquet-edit/venv` con PyArrow e NumPy e lo indica al plugin: l'utente non deve scegliere Python;
- controlla che il motore risponda; se qualcosa manca, il playbook si ferma con il motivo.

Ripetere il ruolo non cambia niente se è già tutto a posto. Dopo un aggiornamento di code-server va rieseguito.

## Variabili

| Variabile | Predefinito | A che cosa serve |
|---|---|---|
| `parquet_edit_checks_code_server` | cerca da solo | cartella di code-server, quella con dentro `lib/vscode`. Serve se è installato in un posto insolito |
| `parquet_edit_checks_prefix` | `/opt/parquet-edit` | dove creare l'ambiente Python |
| `parquet_edit_checks_base_python` | il primo adatto | Python 3.9 o successivo da cui crearlo |
| `parquet_edit_checks_use_python` | | un Python che ha già PyArrow e NumPy, leggibile da tutti: non viene creato niente |
| `parquet_edit_checks_wheels` | | cartella con i pacchetti già scaricati, per nodi senza Internet |
| `parquet_edit_checks_state` | `present` | `absent` disinstalla |

Se code-server sta in una cartella condivisa tra i nodi, esegui il ruolo su un solo nodo e metti anche `prefix` in una cartella condivisa.

## Nodi senza Internet

Su un computer con Internet, con la versione di Python dei nodi (qui 3.9):

```
python3 -m pip download --only-binary=:all: --python-version 3.9 --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 -d wheels pyarrow numpy
```

Poi imposta `parquet_edit_checks_wheels` sul percorso completo della cartella `wheels`.

## Senza Ansible

`sudo bash parquet_edit_checks/files/install.sh` fa lo stesso lavoro su una macchina. Le opzioni sono in testa al file.

---

# Parquet Edit in the code-server of Open OnDemand, for all users

A self-contained Ansible role: it includes the extension and sets up the Python it needs. It does not change the portal, the Open OnDemand Code Server app or the users' settings.

## Use

Copy the `parquet_edit_checks` folder among your roles and add it to the playbook, **after** code-server is installed:

```yaml
- hosts: compute            # the nodes where code-server runs, not the portal
  become: true
  roles:
    - parquet_edit_checks
```

Or, without touching your playbooks, from the folder of this file:

```
ansible-playbook -i INVENTORY install-parquet-edit.yml -e nodi=compute
```

Sessions started after the installation have the extension. Sessions already open must be closed and opened again.

## What it does on each node

- copies the extension to `<code-server>/lib/vscode/extensions/tangrampage.chat-dataset-checks`: code-server shows it to everyone as a built-in extension;
- creates `/opt/parquet-edit/venv` with PyArrow and NumPy and points the extension to it: users do not have to choose Python;
- checks that the engine answers; if something is missing, the playbook stops and says why.

Running the role again changes nothing if everything is in place. Run it again after a code-server upgrade.

## Variables

| Variable | Default | Purpose |
|---|---|---|
| `parquet_edit_checks_code_server` | found automatically | code-server folder, the one containing `lib/vscode`. Needed if it is installed in an unusual place |
| `parquet_edit_checks_prefix` | `/opt/parquet-edit` | where to create the Python environment |
| `parquet_edit_checks_base_python` | first suitable one | Python 3.9 or later to create it from |
| `parquet_edit_checks_use_python` | | a Python that already has PyArrow and NumPy, readable by everyone: nothing is created |
| `parquet_edit_checks_wheels` | | folder with packages already downloaded, for nodes without Internet access |
| `parquet_edit_checks_state` | `present` | `absent` uninstalls |

If code-server is in a folder shared by the nodes, run the role on one node only and put `prefix` in a shared folder too.

## Nodes without Internet access

On a computer with Internet access, with the Python version of the nodes (3.9 here):

```
python3 -m pip download --only-binary=:all: --python-version 3.9 --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 -d wheels pyarrow numpy
```

Then set `parquet_edit_checks_wheels` to the full path of the `wheels` folder.

## Without Ansible

`sudo bash parquet_edit_checks/files/install.sh` does the same job on one machine. The options are at the top of the file.
