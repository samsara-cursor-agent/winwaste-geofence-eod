# Download the Function zip

The upload-ready package is **not** committed (zip artifacts are gitignored). Build it locally:

```bash
git clone https://github.com/samsara-cursor-agent/winwaste-geofence-eod.git
cd winwaste-geofence-eod
./scripts/bundle.sh
```

Then upload this file in Samsara Functions:

`dist/geofence-eod-report.zip`

Handler: `entrypoint.main`  
Secret: `SAMSARA_API_TOKEN`  
Event params: see `functions/geofence-eod-report/import.metadata.json`
