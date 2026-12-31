// The page in one folder over the data at an address: what --page means in the check programs beside this one.
//
// `export` writes the page as index.html, reader.js and the files in parts/, which index.html names by their content and fetches when a view
// needs them (issue #1072). A part that has changed is therefore not at the address, so it is given from the folder too.
import { existsSync } from "node:fs";
import { join } from "node:path";

export async function pageOver(context, address, folder) {
  const give = async (at, file) => { if (existsSync(join(folder, file))) await context.route(address + at, r => r.fulfill({ path: join(folder, file) })); };
  await give("/", "index.html");
  await give("/reader.js", "reader.js");
  // The name is one file name in parts/, never a path out of it. A part the folder does not hold is asked for at the address.
  await context.route(url => url.href.startsWith(address + "/parts/"), r => {
    const name = /^[\w-]+\.(js|css)$/.exec(new URL(r.request().url()).pathname.split("/parts/")[1]), file = name && join(folder, "parts", name[0]);
    return file && existsSync(file) ? r.fulfill({ path: file }) : r.fallback();
  });
}
