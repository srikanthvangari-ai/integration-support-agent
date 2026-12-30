# Setup guide

## 1. Connect your systems

Write a class with the methods of `Systems` in `app/systems.py`:

| Method | Question it answers | Where the answer often comes from |
| --- | --- | --- |
| `interfaces` | Which interfaces exist, and who looks after them? | Interface list or a file |
| `trace` | Where is this message? | Message tracking, log search |
| `health` | Does the consumer run, and how long is the queue? | Kafka or IBM MQ administration, monitoring |
| `target` | Does the target system answer? | Health address of the target, API gateway |
| `failed` | Which messages failed, and why? | Dead letter topic or queue |
| `changes` | What changed recently? | Release history |
| `why_not` | Why is this action not possible now? | Your own rules |
| `act` | Carry out an approved action | Your deployment or administration tools |

Keep the field names of `Simulated`, because the page, the gate and the fixed plan use them. Then pass your class to `build` in `app/main.py`: `serve(build(systems=MySystems()))`.

Start read only. Let `why_not` return "Not allowed yet" for every action.

## 2. Give people access

```
python -m app.main key
```

This prints a key for the person and an entry for the setting `PEOPLE`. Change `name` to the name of the person, and `support` to `lead` for someone who may approve changes. Separate several entries with commas. The setting holds only a fingerprint of the key.

The agent refuses to open to other computers while `PEOPLE` is empty.

## 3. Connect another MCP client

Most desktop assistants and editors read a configuration like this one:

```json
{
  "mcpServers": {
    "integration-support": {
      "command": "C:\\path\\to\\integration-support-agent\\.venv\\Scripts\\python.exe",
      "args": ["-m", "app.mcp_server"],
      "env": { "PYTHONPATH": "C:\\path\\to\\integration-support-agent", "READ_ONLY": "1" }
    }
  }
}
```

With `READ_ONLY` the client can look, but not propose. The client has the same limit of 15 calls. Restart it for a new investigation.

## 4. Run it on Azure

Needs an Azure subscription, the Azure command line and Terraform. **This costs money** as long as it exists.

```
az login
cd infra
copy example.tfvars my.tfvars                     (Mac or Linux: cp)
```

Fill in `my.tfvars`: your subscription, a name for the registry, your own address and the entries from step 2. Then run:

```
terraform init
terraform apply -var-file=my.tfvars
az acr build --registry <your registry name> --image integration-support-agent:1 ..
terraform apply -var-file=my.tfvars -var image_tag=1
```

The last command prints the address of the page. The first `apply` creates the registry, and the second one starts the app from the image.

- The page is only reachable from `allowed_ip_ranges`.
- Every step is one line in Log Analytics.
- The database is inside the container and is lost when the container restarts. The log in Log Analytics stays for 30 days.
- Terraform keeps the values in its state file, including the AI key. Do not commit or share that file.

Remove everything with `terraform destroy -var-file=my.tfvars`.
