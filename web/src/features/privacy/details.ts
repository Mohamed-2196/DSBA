// The privacy notice's facts that only the founder can give, and where Railway keeps the files. The page shows a
// missing one as its placeholder in brackets ("[FULL NAME]"), so the gap can't go unnoticed. Every one is filled
// before students get the address (go-live checklist, J1). The contact email is the exception: with none, the page
// sends people to the Hub's "Report a bug" form instead (founder, 1 Dec 2026).
export interface PrivacyDetails {
  /** the day this text went live, as the page prints it: '30 November 2026' */
  updated: string | null;
  /** who's responsible for students' data, as the page names it */
  fullName: string | null;
  /** where students write to ask for their data, a correction or a deletion; null: the "Report a bug" form */
  contactEmail: string | null;
  /** the production bucket's region: where the uploaded files and the backups are */
  bucketRegion: string | null;
}

export const PRIVACY_DETAILS: PrivacyDetails = {
  updated: '1 December 2026', // the day this text reached production (go-live checklist J1)
  fullName: 'DSBA Hub', // founder, 30 Nov 2026 (COM-372, card 03fe69ee): "put dsba hub not my name"
  // founder, 1 Dec 2026: the free dsbahub.up.railway.app address, so no privacy@dsbahub.com, and no other email on
  // the page ("dont put any"); people reach the founder through the "Report a bug" form, which works signed out
  contactEmail: null,
  bucketRegion: 'Singapore', // Railway buckets prod-files and prod-backups (sin), 29 Nov 2026
};
