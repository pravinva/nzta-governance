// NZTA settings for the Ontos UI. Records (domains, contracts, products) come from Git
// through the pipeline, so the UI hides the places that create objects outside Git.
export const NZTA = {
  /** When false, the UI hides Self-Service (create catalog, schema, dataset) and the New / Upload buttons. */
  allowCreateInUi: false,
  /** Features not used in the NZTA process. They are hidden from the menu, landing page and quick actions. */
  hiddenFeatureIds: [
    'master-data',
    'security-features',
    'entitlements',
    'entitlements-sync',
    'estate-manager',
    'catalog-commander',
    'data-asset-reviews',
  ] as string[],
};

export const isFeatureHidden = (id: string): boolean => NZTA.hiddenFeatureIds.includes(id);

/** Plain-language hints shown as tooltips. They say what each area is for in the NZTA process. */
export const NZTA_HINTS: Record<string, string> = {
  home: 'Your starting point: what needs your attention, plus shortcuts.',
  marketplace: 'Find approved NZTA data products and request access. Start here as a consumer.',
  search: 'Search products, contracts and concepts in one place.',
  'data-catalog': 'Browse the Unity Catalog tables and columns that a platform engineer imported. View only.',
  assets: 'The tables, views and columns imported from Unity Catalog. A platform engineer loads them with the Schema Importer.',
  concepts: 'Business terms and ontologies. They are loaded in Ontos, not from Git.',
  'data-contracts': 'Read a product\u2019s contract: columns, quality rules, owner and tier. Contracts are edited in Git, not here.',
  'data-products': 'Browse products and their output ports. Products are created in Git through a pull request.',
  'my-products': 'The products you have subscribed to.',
  'my-requests': 'Your pending and finished access requests.',
  compliance: 'For the Governance lead: compliance rules, maturity levels and results. Edited here, not in Git.',
  'governance-as-code': 'How domains, contracts and products flow from Git to Unity Catalog and Ontos, and who does what.',
};
export const hintFor = (id: string, fallback?: string): string | undefined => NZTA_HINTS[id] ?? fallback;
