-- Anonymize beneficiary_fraud_review table content
UPDATE
  beneficiary_fraud_review
SET
  reason = ''
WHERE
  reason is not null;