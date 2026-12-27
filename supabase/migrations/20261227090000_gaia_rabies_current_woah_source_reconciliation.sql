-- Reconcile the rabies Terrestrial Code reference to the current WOAH chapter.
-- This change has already been applied to the connected project; this migration
-- records the idempotent source-control equivalent.
insert into public.gaia_taxon_sources
(source_key,source_name,publisher,source_type,source_url,citation,accessed_at,access_level,source_version,verification_status,verification_notes,metadata)
values
('woah_rabies_terrestrial_code_ch8_14_current','Terrestrial Animal Health Code Chapter 8.14 — Infection with rabies virus','World Organisation for Animal Health (WOAH)','intergovernmental','https://www.woah.org/fileadmin/Home/eng/Health_standards/tahc/current/en_chapitre_rabies.htm','WOAH Terrestrial Animal Health Code, current online Chapter 8.14, Article 8.14.1 and Article 8.14.12.','2026-12-27T09:00:00+01:00','open_full_text','Current online edition; Chapter 8.14 (accessed 2026-12-27)','verified','Current online chapter inspected on 2026-12-27; supersedes prior 2024 Chapter 8.15 reference for current-code assertions.','{"chapter":"8.14","articles":["8.14.1","8.14.12"],"edition":"current online edition accessed 2026-12-27","retrieval":"web_accessible_html","claim_review":"pending","current_chapter_verified":true,"chapter_correction_from":"8.15 (2024 path)"}'::jsonb)
on conflict(source_key) do update set
source_url=excluded.source_url,citation=excluded.citation,accessed_at=excluded.accessed_at,
access_level=excluded.access_level,source_version=excluded.source_version,
verification_status=excluded.verification_status,verification_notes=excluded.verification_notes,
metadata=excluded.metadata,updated_at=now();

update public.gaia_vet_disease_hosts
set source_id=(select source_id from public.gaia_taxon_sources where source_key='woah_rabies_terrestrial_code_ch8_14_current'),
notes='WOAH current Terrestrial Code Chapter 8.14 Article 8.14.1 states rabies is transmissible to all mammals; this taxon link remains pending veterinary review.'
where disease_id=(select disease_id from public.gaia_vet_diseases where disease_key='rabies')
and source_id=(select source_id from public.gaia_taxon_sources where source_key='woah_rabies_terrestrial_code_ch8_15_2024');

update public.gaia_vet_disease_signs
set evidence_excerpt=case sign_key
 when 'behavioural_change' then 'sudden behavioural changes'
 when 'ataxia' then 'ataxia (a lack of muscle control or coordination of voluntary movements)'
 when 'progressive_paralysis' then 'progressive paralysis'
 when 'seizures' then 'seizures'
 when 'dysphagia' then 'breathing and swallowing difficulties'
 when 'excessive_salivation' then 'excessive salivation'
 when 'aggression' then 'aggressivity and/or self-mutilation'
 else evidence_excerpt end,
 notes='Reconciled against current WOAH rabies disease page, accessed 2026-12-27. Clinical sign remains non-specific and pending veterinary review.',
 metadata=coalesce(metadata,'{}'::jsonb) || jsonb_build_object('source_section','What is rabies?','source_checked_at','2026-12-27','source_version','current page')
where disease_id=(select disease_id from public.gaia_vet_diseases where disease_key='rabies');
