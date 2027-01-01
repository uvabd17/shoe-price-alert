# Shoe price alert

Checks Tata CLiQ twice a day for one shoe size. Opens an issue when a price reaches its target, or when the size sells out or comes back.

- Change shoes or targets in `shoes.json`. `code` is the end of the product link after choosing the size.
- Past prices are in `history.csv`.
- To stop it: Actions > Check shoe prices > Disable workflow.
