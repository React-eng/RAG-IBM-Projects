"""
Sample draft + test questions shown when the page first loads.

The company is fictional. The draft has a few deliberate problems so every
status shows up on first load:

  * "How many days do I have to return an item?" -> CONFLICT
      The Returns section says 30 days, but an older FAQ line still says 45 days.
  * "Do you match competitor prices?"          -> NO ANSWER (the draft never says)
  * "Is there a fee to fix a broken zipper?"  -> MISSING FACT
      The repairs section is found, but it never states the fee the test expects.
  * the rest                                   -> PASS
"""

SAMPLE_DRAFT = """# Larchwood Outfitters: Returns & Repairs

## Returns
You can return unused gear within 30 days of delivery for a full refund. Items must have their original tags attached. Refunds go back to the original payment method within 5 business days of the item reaching our warehouse.

Worn footwear can't be returned unless it has a manufacturing defect.

## Return shipping
Return shipping is free for members of the Larchwood Trail Club. Everyone else pays a flat $6 label fee, which we take off the refund.

## Repairs
We repair tents, packs and jackets we sold, even after the return window closes. Drop the item at any store or mail it with the repair form. Most repairs take about 3 weeks.

Zipper replacements are handled by our partner workshop.

## Gift cards
Gift cards never expire and can be used online or in store. They can't be exchanged for cash.

## FAQ
**Can I return a sale item?** Yes. Sale items follow the same rules as full-price items.

**What if I miss the deadline?** You have 45 days to return items bought during the holiday season, otherwise we offer store credit.
"""

SAMPLE_TESTS = [
    {"id": "t1", "question": "How many days do I have to return an item?", "expect": ["30 days"]},
    {"id": "t2", "question": "How fast will I get my refund?", "expect": ["5 business days"]},
    {"id": "t3", "question": "Who pays for return shipping?", "expect": ["$6"]},
    {"id": "t4", "question": "Can I return shoes I've already worn?", "expect": ["manufacturing defect"]},
    {"id": "t5", "question": "How long does a repair take?", "expect": ["3 weeks"]},
    {"id": "t6", "question": "Is there a fee to fix a broken zipper?", "expect": ["$15"]},
    {"id": "t7", "question": "Do gift cards expire?", "expect": ["never expire"]},
    {"id": "t8", "question": "Do you match competitor prices?", "expect": []},
]
