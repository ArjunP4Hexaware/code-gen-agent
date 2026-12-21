/* post269: the header's "User manual" download, right of the theme toggle (as the
   unified console's STTM agent has it). The PDF is public/codegen-agent-user-manual.pdf,
   built from the manual's .docx by tools/docs/build_user_manual.py; served at / with
   the rest of dist. Below 1100 px only the icon shows (the label is the tooltip and the
   accessible name). */
export const MANUAL_HREF = "/codegen-agent-user-manual.pdf";
export const MANUAL_FILE = "CodeGen Agent User Manual.pdf";

export function ManualLink() {
  return (
    <a
      className="header-btn manual-link"
      id="manual-link"
      href={MANUAL_HREF}
      download={MANUAL_FILE}
      title="Download the user manual (PDF)"
      aria-label="Download the user manual (PDF)"
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
           strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 3v12M7 10l5 5 5-5M5 21h14" />
      </svg>
      <span className="btn-label">User manual</span>
    </a>
  );
}
