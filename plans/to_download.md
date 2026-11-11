# FinnGen multiome: not downloaded yet

Bucket: `gs://finngen-public-data-multiome/` (public, no login). Already downloaded (~5 GB): `cis` eQTL/caQTL, `peak_gene_links` (both tiers), `cascade`, `coloc`, consensus peaks BED, in `temp/finngen_multiome/`.

| Prefix | Files | Size |
|---|---|---|
| `eQTL/finemapping/` | 3036 | 294 GB |
| `caQTL/finemapping/` | 3036 | 180 GB |
| `atac_peaks/*.bw` | 54 | 90 GB |
| `caQTL/cis_nominal/` | 66 | 68 GB |
| `eQTL/cis_nominal/` | 66 | 46 GB |

Download one prefix (run from the target dir; manifest is `temp/finngen_multiome/manifest.tsv`):

```
gsutil -m cp -r gs://finngen-public-data-multiome/eQTL/cis_nominal .
# or without gsutil:
grep '^eQTL/cis_nominal/' manifest.tsv | cut -f1 | xargs -P 6 -I{} sh -c 'mkdir -p $(dirname {}); curl -sfL -C - -o {} https://storage.googleapis.com/finngen-public-data-multiome/{}'
```

Verify with the `md5` column of the manifest.
