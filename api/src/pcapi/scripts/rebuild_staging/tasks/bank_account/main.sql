-- Set fake IBAN and BIC in `bank_account`
UPDATE bank_account SET iban = fake_iban_from_id(id);