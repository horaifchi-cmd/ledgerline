import { getMeta } from "@/lib/api";
import { SearchClient } from "@/components/search-client";
import { Eyebrow } from "@/components/ui";
import { COPY } from "@/lib/copy";

export const metadata = { title: "Search" };

export default async function SearchPage() {
  const meta = await getMeta();

  return (
    <>
      <div className="page-head">
        <div className="grow">
          <Eyebrow>Search · US-listed stocks and ETFs</Eyebrow>
          <h1 className="display">
            Find the name. <em>Then the evidence.</em>
          </h1>
          <p className="sub">{COPY.search.intro}</p>
        </div>
      </div>
      <SearchClient universeSize={meta.universeSize} asOf={meta.asOf} />
    </>
  );
}
