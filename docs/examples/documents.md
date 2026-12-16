# Documents

A `.compasscene` document stores the scene hierarchy, display settings, annotations, and inventory. The script saves a scene to a fresh temporary directory, starts a new document, and reopens the archive in the same Viewer.

```sh {.example-code}
uv run python docs/examples/documents.py
```

![Reopened survey document with Survey block in the viewport and Scene tree](images/documents.png)

The script prints the archive path. In **Scene**, inspect the restored **Survey block**. In **Data**, find the **Spare point** that was saved with the document. Edit a setting and choose **File → Save Document** to write the changes to the same archive.

```{.python .example-code}
--8<-- "docs/examples/documents.py"
```
