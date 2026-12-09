# NZTA governance as code: handover

This repository holds the data-product code, the data contracts, the Ontos marketplace app and
the scripts that deploy them to an Azure Databricks workspace with Azure DevOps. Every value that
belongs to one deployment (workspace, warehouse, catalogs, Ontos app, Azure DevOps, Entra
identities, owner) is a parameter, so the same code deploys to any workspace.

## 1. Set the parameters

```bash
cp deploy/params.env.example deploy/params.env   # fill in every value
python3 scripts/render-params.py deploy/params.env
```

`render-params.py` writes the values into the config files, bundles, pipelines, contracts and
scripts. It stops if any value is still a placeholder, and lists any token it could not place.
Commit the result. `deploy/params.env` is git-ignored.

Nothing in the parameter file is a secret. Tokens, client secrets and PATs stay out of the
repository. Use a Databricks CLI profile, an Azure DevOps service connection, and the pipeline's
managed identity.

## 2. Build the Ontos frontend

`setup/nzta/deploy_ontos.sh` deploys a built app. Build it first (see `ontos-src/CONFIGURING.md`),
so that `ontos-src/src/backend/static` exists. Build output is not in this repository.

## 3. Deploy the marketplace (Ontos)

```bash
PROFILE=<your CLI profile> ONTOS_SRC=ontos-src/src bash setup/nzta/deploy_ontos.sh
```

The script creates the Lakebase project, the app catalog, the volume and the app, then deploys.
The app's display name, logo and theme come from the `UI_*` settings in `ontos-src/src/app.yaml`, which the render step fills in.

## 4. Set up Azure DevOps and the pipelines

See `setup/nzta/ado_bootstrap.md`. `scripts/nzta/split_and_push.sh <org> <project>` splits this
tree into one Azure DevOps repository per component and pushes them.

## 5. Land the source data and build the products

```bash
python3 setup/nzta/land_data.py --catalog <DATA_CATALOG_DEV> --profile <your CLI profile>
```


## What is not in this repository

- Talk tracks and the walkthrough tooling. The interactive workflow diagrams are in
  `docs/workflows/` (`how-it-works.html`, `architecture-flows.html`, `architecture-document.html`).
- Build output, virtual environments and rendered images.
- Upstream Ontos sample data. It is left as it came from the Ontos project.

## Known gaps to decide before go-live

- **Catalog layout.** Each environment has one data catalog (`DATA_CATALOG_DEV` / `_PROD`). The
  reference deployment split the products across three catalogs by domain. Decide the layout,
  then set the catalogs to match.
- **Access principals.** The `access` files in `data-contracts` name the people and groups that
  can read each product. Replace them with your own groups.
- **Sample owners.** The contracts use sample owner and steward addresses under `nzta.govt.nz`.
  Replace them with the real owners.
