"""Inside Airbnb: short-term-rental supply per EU area, from its quarterly
snapshots (https://insideairbnb.com/get-the-data/, CC BY 4.0).

This is not Airbnb's own API (there is none; see ingestion.airbnb). Inside
Airbnb publishes its datasets under CC BY 4.0, which is the licence the
no-scraping rule asks for. Credit: "Source: Inside Airbnb, <area>, <date>".

Only aggregates are kept: listing counts, entire-home share, multi-listing
host share, active listings, median availability and median price per area
and snapshot, plus listings by room type. Host names, host ids and listing
ids are read in memory and never stored or archived (GDPR). The raw CSVs
are not archived either; the archive row holds the aggregates and the
source URLs. Inside Airbnb asks people not to republish its raw files.

Only the last 12 months are public, so each run keeps every snapshot it
has not stored yet; history builds up from the first run.
"""
