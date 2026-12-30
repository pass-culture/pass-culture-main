CREATE OR REPLACE FUNCTION fake_ds_technical_id_from_id(id BIGINT)
  RETURNS TEXT AS $$
BEGIN
  RETURN 'DOSSIER=PROD=' || "id"::text || '==';
END; $$
LANGUAGE plpgsql;