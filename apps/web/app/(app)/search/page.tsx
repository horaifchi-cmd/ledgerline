import { getMeta } from "@/lib/api";
import { SearchClient } from "@/components/search-client";
import { Eyebrow } from "@/components/ui";

export const metadata = { title: "Search" };

export default async function SearchPage() {
  const meta = await getMeta();

  return (
    <>
      <div className="page-head">
        <div className="grow">
          <Eyebrow>Universe · US-listed stocks and ETFs</Eyebrow>
          <h1 className="display">
            Find the name. <em>Then the evidence.</em>
          </h1>
          <p className="sub">
            Search runs against the reference universe in PostgreSQL and is scoped to your
            account. Only instruments with a verified data mapping can be opened; quotes here
            are synthetic and labelled delayed.
          </p>
        </div>
      </div>
      <SearchClient universeSize={meta.universeSize} asOf={meta.asOf} />
    </>
  );
}
