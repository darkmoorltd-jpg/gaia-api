# BioID Observation Retention and Purge

A Supabase `pg_cron` job named `darkmoorai-bioid-expired-observation-purge` runs once per minute. It marks expired issued liveness sessions as expired and deletes their frame receipt rows, including AES-GCM observation ciphertext and frame digests. It also removes frame rows older than two minutes.

The purge function is SECURITY DEFINER with an empty search_path and is not executable by anon or authenticated. The scheduled job runs under the database job owner. The API service role can execute the function for controlled operations.

This is a bounded retention mechanism, not a guarantee of immediate deletion: abandoned session observations may remain until the next scheduled run. Backups and database WAL retention are governed separately by the database provider. Do not claim instant erasure or full NDPA compliance.
