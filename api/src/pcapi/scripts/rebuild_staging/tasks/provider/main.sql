UPDATE
  provider
SET
  "bookingExternalUrl" = 'http://mock-api-billeterie.mock-api-billeterie.svc.cluster.local:5003/tickets/create',
  "cancelExternalUrl" = 'http://mock-api-billeterie.mock-api-billeterie.svc.cluster.local:5003/tickets/cancel'
WHERE 
  "bookingExternalUrl" IS NOT NULL 
  AND "cancelExternalUrl" IS NOT NULL;

UPDATE
  provider
SET 
  "notificationExternalUrl" = 'http://mock-api-billeterie.mock-api-billeterie.svc.cluster.local:5003/notify'
WHERE
  "notificationExternalUrl" IS NOT NULL;

UPDATE
  provider
SET
  "hmacKey" = 's3cr3tK3y'
WHERE
  "hmacKey" IS NOT NULL;