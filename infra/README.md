# The mailbox in the cloud

Terraform builds this from the files in this folder:

```
upload -> bucket -> queue -> worker -> database, then the file is deleted from the bucket
                      | failed 3 times
                      v
                 queue "failed" -> alarm
```

| File | What is in it |
|---|---|
| `main.tf` | What is built: bucket, queues, safe for the keys, permissions, alarm |
| `provider.tf` | How Terraform reaches the cloud |
| `variables.tf` | What can be chosen: practice or real, name, region |
| `outputs.tf` | What Terraform tells us at the end |

## Try it for free

Needs Docker and Terraform. The practice cloud is [Floci](https://github.com/floci-io/floci), a free copy
of AWS that runs on your own computer. No account and no payment card.

```bash
bash scripts/practice_cloud.sh          # start the practice cloud
export TF_DATA_DIR=/tmp/documind-tf     # the AWS plugin is big; keep it out of the project
terraform -chdir=infra init             # download the plugin
terraform -chdir=infra plan             # show what would be built, change nothing
terraform -chdir=infra apply            # build it

python scripts/cloud.py upload data/invoices/lamps.pdf
python scripts/cloud.py worker          # needs Sentinel and the database

terraform -chdir=infra destroy          # tear everything down again
```

## Real AWS

Not tried. It needs an account, can cost money, and at least:

- `-var practice=false -var environment=live -var bucket_suffix=-4711 -var alarm_email=...`
- a shared place for Terraform's notebook (the state file), with a lock, instead of a local file;
- a computer for the worker and a database, which are not part of this recipe;
- `DOCUMIND_ENV=live` and `DOCUMIND_BUCKET=...` for the worker.
