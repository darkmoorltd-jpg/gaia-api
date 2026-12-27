alter table public.farmer_registry
  add column if not exists enterprises jsonb not null default '[]'::jsonb;

create or replace function public.sync_farmer_verification_farm_data()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  d jsonb;
begin
  d := coalesce(new.kyc_data->'farm_data', '{}'::jsonb);
  if jsonb_typeof(d) <> 'object' or d = '{}'::jsonb then
    return new;
  end if;

  update public.farmer_registry
  set
    farmer_category = coalesce(nullif(d->>'farmer_category',''), farmer_category),
    farmer_subcategory = coalesce(nullif(d->>'farmer_subcategory',''), farmer_subcategory),
    primary_crops = coalesce(nullif(d->>'primary_crops',''), primary_crops),
    enterprise_count = coalesce(nullif(d->>'enterprise_count','')::integer, enterprise_count),
    enterprise_unit = coalesce(nullif(d->>'enterprise_unit',''), enterprise_unit),
    farm_size_acres = coalesce(nullif(d->>'farm_size_acres','')::numeric, farm_size_acres),
    land_area_hectares = coalesce(nullif(d->>'land_area_hectares','')::numeric, land_area_hectares),
    farm_size_scale = coalesce(nullif(d->>'farm_size_scale',''), farm_size_scale),
    land_tenure = coalesce(nullif(d->>'land_tenure',''), land_tenure),
    title_type = coalesce(nullif(d->>'title_type',''), title_type),
    title_number = coalesce(nullif(d->>'title_number',''), title_number),
    farm_orientation = coalesce(nullif(d->>'farm_orientation',''), farm_orientation),
    farming_practices = coalesce(d->'farming_practices', farming_practices),
    farming_season = coalesce(nullif(d->>'farming_season',''), farming_season),
    current_season = coalesce(nullif(d->>'current_season',''), current_season),
    livestock_breed = coalesce(nullif(d->>'livestock_breed',''), livestock_breed),
    vaccination_status = coalesce(nullif(d->>'vaccination_status',''), vaccination_status),
    water_source = coalesce(nullif(d->>'water_source',''), water_source),
    storage_type = coalesce(nullif(d->>'storage_type',''), storage_type),
    farm_assets = coalesce(d->'assets', farm_assets),
    asset_photo_url = coalesce(nullif(d->>'asset_photo_url',''), asset_photo_url),
    enterprises = coalesce(d->'enterprises', enterprises),
    gps_lat = coalesce(nullif(d->>'gps_lat','')::numeric, gps_lat),
    gps_lon = coalesce(nullif(d->>'gps_lon','')::numeric, gps_lon),
    farm_polygon_geojson = coalesce(d->'farm_polygon_geojson', farm_polygon_geojson),
    polygon_area_hectares = coalesce(nullif(d->>'polygon_area_hectares','')::numeric, polygon_area_hectares),
    polygon_centroid_lat = coalesce(nullif(d->>'polygon_centroid_lat','')::numeric, polygon_centroid_lat),
    polygon_centroid_lon = coalesce(nullif(d->>'polygon_centroid_lon','')::numeric, polygon_centroid_lon),
    household_size = coalesce(nullif(d->>'household_size','')::integer, household_size),
    literacy_level = coalesce(nullif(d->>'literacy_level','')::integer, literacy_level),
    education_level = coalesce(nullif(d->>'education_level','')::integer, education_level),
    disability = coalesce(nullif(d->>'disability',''), disability),
    vulnerability_status = coalesce(d->'vulnerability_status', vulnerability_status),
    has_credit_access = coalesce(nullif(d->>'has_credit_access','')::boolean, has_credit_access),
    has_insurance = coalesce(nullif(d->>'has_insurance','')::boolean, has_insurance),
    insurance_provider = coalesce(nullif(d->>'insurance_provider',''), insurance_provider),
    insurance_policy_number = coalesce(nullif(d->>'insurance_policy_number',''), insurance_policy_number),
    received_subsidy = coalesce(nullif(d->>'received_subsidy','')::boolean, received_subsidy),
    other_income_source = coalesce(nullif(d->>'other_income_source',''), other_income_source),
    is_coop_member = coalesce(nullif(d->>'is_coop_member','')::boolean, is_coop_member),
    coop_name = coalesce(nullif(d->>'coop_name',''), coop_name),
    coop_role = coalesce(nullif(d->>'coop_role',''), coop_role),
    coop_joined_year = coalesce(nullif(d->>'coop_joined_year','')::integer, coop_joined_year),
    sells_to = coalesce(d->'sells_to', sells_to),
    has_contract_farming = coalesce(nullif(d->>'has_contract_farming','')::boolean, has_contract_farming),
    contract_buyer = coalesce(nullif(d->>'contract_buyer',''), contract_buyer),
    fertilizer_brand = coalesce(nullif(d->>'fertilizer_brand',''), fertilizer_brand),
    fertilizer_kg_per_season = coalesce(nullif(d->>'fertilizer_kg_per_season','')::numeric, fertilizer_kg_per_season),
    seed_source = coalesce(nullif(d->>'seed_source',''), seed_source),
    pesticide_usage = coalesce(nullif(d->>'pesticide_usage',''), pesticide_usage),
    updated_at = now()
  where user_id = new.user_id;

  return new;
end;
$$;

drop trigger if exists trg_sync_farmer_verification_farm_data on public.farmer_verifications;
create trigger trg_sync_farmer_verification_farm_data
after insert or update of kyc_data on public.farmer_verifications
for each row
execute function public.sync_farmer_verification_farm_data();
