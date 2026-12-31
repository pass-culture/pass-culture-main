-- Deactivate the related offers
-- Analysis of the query: https://passculture.atlassian.net/browse/PC-28443
-- TL;DR: It takes about 100 seconds, and uses the indexes. No seq scan of the offer table is happening.
-- This is the best we can do to avoid a full table scan.
UPDATE
  offer
SET
  "isActive" = false
FROM
  venue_provider
JOIN
  provider ON provider.id = venue_provider."providerId"
WHERE
  venue_provider."venueId" = offer."venueId"
  AND provider."localClass" = 'BoostStocks';