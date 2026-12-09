# Azure DevOps bootstrap (manual once)

Create the organisation under the field-eng / `DataBricksInc` tenant, then run the commands below.

## 1. Create the organisation

Open https://aex.dev.azure.com/?accountCreate=true  
Name suggestion: `nzta-governance` (or your existing org).  
Region: whatever Azure DevOps offers closest to Australia / East US.

Then:

```bash
export AZURE_DEVOPS_EXT_ORGANIZATION=https://dev.azure.com/<org>
az devops configure --defaults organization=$AZURE_DEVOPS_EXT_ORGANIZATION
az devops project create --name nzta-governance --visibility private --source-control git --process Agile
```

## 2. Split into the three repo groups

From this checkout:

```bash
./scripts/split-repos.sh   # see docs/04 — creates dp-integration, data-contracts, and product repos
```

Or create empty repos and push:

```bash
for r in dp-integration data-contracts dp-vehicle dp-citizen dp-asset \
         dp-road-safety-performance dp-network-planning dp-asset-maintenance dp-daily-network-ops; do
  az repos create --project nzta-governance --name $r
done
```

## 3. Service connection (WIF)

```bash
# After setup/publisher-identity.sh prints the client id:
az devops service-endpoint create --service-endpoint-configuration <wif-json>
```

Put the ARM service connection name `__ADO_SERVICE_CONNECTION__` (managed identity `__PUBLISHER_IDENTITY__`, federated credential `ado-__ADO_SERVICE_CONNECTION__`) into both `dp-integration/config/environments/*.yml`.

## 4. Pipelines

- `data-contracts/pipelines/contract-ci.yml` — PR validation
- `data-contracts/pipelines/publish.yml` — after merge
- each `dp-*/pipelines/deploy.yml` — bundle deploy

Create Environments `*-dev` and `*-prod` with Approvals on prod.
