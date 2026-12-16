# Working with Data

The Data tab lists the items in a document. Both box placements share one box item. `viewer.add_data()` puts a spare point in the inventory so you can place it later.

```sh {.example-code}
uv run python docs/examples/working_with_data.py
```

![Data tab with Shared box selected, both placements highlighted, and Spare point listed](images/working-with-data.png)

1. Open **Data** and select **Shared box**. Both placements highlight.
2. Select **Spare point**. The point is in the inventory and has no scene placement yet.
3. Click **Add to Scene** to place the point, then find it in the **Scene** tree.

```{.python .example-code}
--8<-- "docs/examples/working_with_data.py"
```
