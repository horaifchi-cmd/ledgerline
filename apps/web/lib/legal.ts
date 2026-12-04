// Draft · needs legal review. Not reviewed by a lawyer; see docs/legal/README.md.
// This wording describes what the application does today. Change it when the
// application changes.

export type LegalSection = { heading: string; body?: string[]; points?: string[] };
export type LegalDoc = { title: string; intro: string; sections: LegalSection[]; contact: string | null };

export const LEGAL_UPDATED = "December 4, 2026";

export function operator(env: Record<string, string | undefined> = process.env) {
  return {
    name: env.LEGAL_ENTITY_NAME?.trim() || "the operator of Ledgerline",
    contact: env.LEGAL_CONTACT_EMAIL?.trim() || null,
  };
}

const contactLine = (contact: string | null) =>
  contact ? `Write to ${contact}.` : "A contact address will be published here before public launch.";

export function privacyPolicy(who = operator()): LegalDoc {
  return {
    title: "Privacy Policy",
    contact: who.contact,
    intro: `This explains what information Ledgerline handles and why. Ledgerline is run by ${who.name}.`,
    sections: [
      {
        heading: "What we collect",
        points: [
          "Your email address, used to sign you in.",
          "If you use Google sign-in: your Google account identifier, email address and name. We never see your Google password.",
          "Your settings, such as time zone, preferred timeframe and depth, and any risk limits you enter.",
          "Your watchlist, the reports you generate, the versions of them, and the notes you write.",
          "Your credit history, how many report questions you ask each month, and a record of account actions such as adding to your watchlist or deleting a report.",
          "The internet address (IP) a sign-in code was requested from, to limit abuse.",
        ],
      },
      { heading: "No passwords", body: ["We don't ask for or store passwords. Sign-in codes expire quickly and are stored only in a scrambled form."] },
      {
        heading: "Who else processes information",
        points: [
          "An email delivery provider receives your address in order to send you sign-in codes.",
          "Google, if you choose Google sign-in.",
          "A third-party AI provider writes the optional summary on a report. It receives the report's market figures, such as the ticker, prices and indicator readings. It does not receive your name, email, notes or settings.",
          "The companies that host the website and database store the information above on our behalf.",
        ],
      },
      { heading: "The risk calculator", body: ["The numbers you type into the calculator are worked out in your browser and aren't saved by us. If you're signed in and ask for a ticker's average range, that ticker is sent to our server."] },
      {
        heading: "Cookies",
        points: [
          "A sign-in cookie keeps you signed in for up to 7 days.",
          "A short-lived cookie, for about 10 minutes, protects Google sign-in while it happens.",
          "A cookie remembers your cookie choice for 6 months.",
          "We don't currently use analytics or advertising cookies. If we add any, they stay off unless you allow them.",
        ],
      },
      { heading: "How long we keep it", body: ["We keep your account information while your account exists. Your plan limits how far back you can see reports; older ones are hidden, not erased. We don't yet delete old sign-in records automatically."] },
      {
        heading: "Deleting your account",
        body: [
          "You can delete your account in Settings. This removes your email and name, your settings, watchlist, reports, versions, notes, sign-in records and activity record.",
          "Credit history entries are kept without your name or email. Until the end of that month we keep a scrambled fingerprint of your address, so monthly free credits can't be reset; it is removed after that.",
          "Copies in database backups, and records held by the email and AI providers, are not erased at that moment.",
          `If you can't sign in, ask us to delete it. ${contactLine(who.contact)}`,
        ],
      },
      { heading: "Moving reports to the trash", body: ["Reports can be moved to the trash and restored; that does not erase them."] },
      { heading: "Your choices", body: [`You can ask for a copy of your information, ask us to correct it, or object to how it's used. ${contactLine(who.contact)}`] },
      { heading: "Changes", body: ["If this policy changes in a way that matters, we'll say so on this page and update the date."] },
    ],
  };
}

export function termsOfService(who = operator()): LegalDoc {
  return {
    title: "Terms of Service",
    contact: who.contact,
    intro: `These terms apply when you use Ledgerline, run by ${who.name}. By using it you agree to them.`,
    sections: [
      { heading: "What Ledgerline is", body: ["A research tool that describes the price structure of selected US-listed stocks and ETFs. It isn't a broker, an adviser or a trading service. It can't place, route or manage orders."] },
      { heading: "Not advice", body: ["Nothing in Ledgerline is investment, financial, legal or tax advice, or a recommendation to buy, sell or hold anything. Your decisions are your own. Read the Risk Disclaimer."] },
      { heading: "Beta and demo data", body: ["Ledgerline is in early testing. Where it says demo data, prices are sample values and not live or past market prices. Features may change, break or be removed."] },
      { heading: "Who can use it", body: ["You must be at least 18 and able to enter into these terms. Keep access to your email secure, because anyone who can read it can sign in as you."] },
      { heading: "Plans and credits", body: ["The Free plan includes a monthly number of credits and other limits shown in the app. Credits have no cash value, can't be transferred, and unused monthly credits don't carry over. Paid plans aren't on sale yet; their terms will be shown before you can buy."] },
      {
        heading: "Acceptable use",
        points: [
          "Don't try to get around limits, create accounts in bulk, or disrupt the service.",
          "Don't scrape it or resell its data or reports.",
          "Don't present its output as advice to others.",
        ],
      },
      { heading: "AI summaries", body: ["Written summaries are produced by an AI system and checked automatically against the report's figures. The checks reduce errors but can't remove them. Rely on the figures and their evidence, and verify anything that matters."] },
      { heading: "Availability and liability", body: ["Ledgerline is provided as it is, without promises that it will be accurate, complete or available. To the extent the law allows, we aren't liable for trading losses or other losses arising from using it or being unable to use it."] },
      { heading: "Ending access", body: ["You can stop using Ledgerline at any time. We may suspend accounts that break these terms."] },
      { heading: "Contact", body: [contactLine(who.contact)] },
    ],
  };
}

export function riskDisclaimer(who = operator()): LegalDoc {
  return {
    title: "Risk Disclaimer",
    contact: who.contact,
    intro: "Trading and investing can lose you money, including all of it. Please read this before relying on anything here.",
    sections: [
      { heading: "Research only", body: ["Ledgerline describes what price data shows. It doesn't predict prices, set targets, estimate probabilities or tell you what to do."] },
      { heading: "Levels, trends and scenarios", body: ["Support and resistance levels, trend readings and scenarios are rules applied to past bars. Price often moves through a level or against a reading. A scenario is a condition to watch, not an expectation."] },
      { heading: "The data", body: ["Where it says demo data, prices are invented sample values and must not be used for any trading decision. Any market data added later may be delayed, incomplete or wrong."] },
      { heading: "The calculator", body: ["Position size arithmetic assumes you can exit at your stop price. Gaps, slippage, fees, halts and borrowed money can make a loss much larger than the figure shown."] },
      { heading: "AI summaries", body: ["An AI system can phrase things badly or misread figures, even after automatic checks."] },
      { heading: "Your responsibility", body: ["Consider your own circumstances, and speak to a licensed professional if you need advice."] },
      { heading: "Contact", body: [contactLine(who.contact)] },
    ],
  };
}
