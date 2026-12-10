# Manual checks

Each script is the terminal command written as a small Python file. Open the script and edit its `folder_path` variable to point at the dossier you want. Use the same dossier path in the registry, intake, form, document, and evidence-builder scripts.

From the `branch-AirFryer` project root, run one script at a time:

```powershell
python "manual tests\registry_test.py"
python "manual tests\intake_test.py"
python "manual tests\form_extraction_test.py"
python "manual tests\document_extraction_test.py"
python "manual tests\evidence_builder_test.py"
```

When you run a script, it prints its JSON result and creates/overwrites its matching result file under `manual tests/results manual test/`.

`evidence_builder_test.py` runs intake, runs the extractors for valid files, passes both into the evidence builder, and prints the EvidenceStore record count and schema-validation result. It saves the EvidenceStore JSON itself as `evidence_builder_test_result.json`.

## Use your own dossier

Create a folder under `manual tests/data tests/`, such as `my-example/`, then edit `folder_path` in the script:

```python
folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests\my-example")
```

Put `claim.json` or `claim_example.json` and its referenced text, PDF, or image files directly inside the dossier folder. The form-extraction script accepts either name. The expected form shape is in `branch-AirFryer/data/sample-claim/claim.json`.

For a missing-attachment check, make a copy of your dossier, remove one file that is still listed in the copy's form `attachments`, and set `folder_path` in `missing_attachment_test.py` to that copy. Then run:

```powershell
python "manual tests\missing_attachment_test.py"
```

This script only validates the folder you point it at; it does not remove or copy files.
