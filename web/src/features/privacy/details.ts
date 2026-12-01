// The privacy notice's facts that only the founder can give, and where Railway keeps the files. The page shows a
// missing one as its placeholder in brackets ("[FULL NAME]"), so the gap can't go unnoticed. Every one is filled
// before students get the address (go-live checklist, J1).
export interface PrivacyDetails {
  /** the day this text went live, as the page prints it: '30 November 2026' */
  updated: string | null;
  /** who's responsible for students' data, as the page names it */
  fullName: string | null;
  /** where students write to ask for their data, a correction or a deletion */
  contactEmail: string | null;
  /** the production bucket's region: where the uploaded files and the backups are */
  bucketRegion: string | null;
}

export const PRIVACY_DETAILS: PrivacyDetails = {
  updated: null,
  fullName: 'DSBA Hub', // founder, 30 Nov 2026 (COM-372, card 03fe69ee): "put dsba hub not my name"
  contactEmail: 'privacy@dsbahub.com', // founder, 15 Nov 2026: no postal address; name and this email only
  bucketRegion: null,
};
