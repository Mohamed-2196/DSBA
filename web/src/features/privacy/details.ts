// The privacy notice's facts that only the founder can give, and where Railway keeps the files. The page shows a
// missing one as its placeholder in brackets ("[FULL NAME]"), so the gap can't go unnoticed. Every one is filled
// before students get the address (go-live checklist, J1).
export interface PrivacyDetails {
  /** the day this text went live, as the page prints it: '30 November 2026' */
  updated: string | null;
  /** the person responsible for students' data */
  fullName: string | null;
  /** where students write to ask for their data, a correction or a deletion */
  contactEmail: string | null;
  /** the production bucket's region: where the uploaded files and the backups are */
  bucketRegion: string | null;
}

export const PRIVACY_DETAILS: PrivacyDetails = {
  updated: '1 December 2026', // the day this text reached production (go-live checklist J1)
  fullName: 'Mohamed Alnooh', // founder, 13 Nov 2026: as in the footer
  // founder, 1 Dec 2026: the free dsbahub.up.railway.app address, so no privacy@dsbahub.com; a new Gmail for the Hub
  // goes here once the founder gives it (until then the page shows the [CONTACT EMAIL] gap)
  contactEmail: null,
  bucketRegion: 'Singapore', // Railway buckets prod-files and prod-backups (sin), 29 Nov 2026
};
