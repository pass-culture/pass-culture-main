-- Delete all other beneficiary_fraud_check rows
DELETE FROM
  beneficiary_fraud_check
WHERE 
  "type" NOT IN (
    'JOUVE',
    'EDUCONNECT',
    'UBBLE',
    'DMS',
    'INTERNAL_REVIEW',
    'PHONE_VALIDATION',
    'HONOR_STATEMENT',
    'USER_PROFILING'
  );