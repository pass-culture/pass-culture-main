-- Set fake IBAN and BIC in `bank_account` and `payment` table.
UPDATE 
  payment
SET 
  iban = fake_iban_from_id(id),
  bic = fake_bic_from_id(id)
WHERE 
  payment.iban IS NOT NULL;
