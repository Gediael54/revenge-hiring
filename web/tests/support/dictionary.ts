import rows from "../../../api/tests/fixtures/catalog_rows.json";
import { buildTechDictionary, type TechDictionary } from "@/lib/technologies";

/**
 * The real technology dictionary, built from the snapshot of the catalog seed the backend tests use
 * (api/tests/fixtures/catalog_rows.json; tests/integracao/test_catalog.py checks the database equals it), so the
 * engines' tests read jobs and text with the same terms production does.
 */
export const DICTIONARY: TechDictionary = buildTechDictionary({
  areas: rows.catalog_areas,
  keywords: rows.catalog_area_keywords,
  synonyms: rows.technology_synonyms,
  implications: rows.technology_implications,
  caseSensitive: rows.technology_case_sensitive,
});
