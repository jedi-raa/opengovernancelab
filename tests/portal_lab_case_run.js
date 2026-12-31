// The page's own code for a case in Lovlab, run without a page.
const fs = require("fs"), path = require("path"), src = name => fs.readFileSync(path.join(__dirname, "..", "site", "portal", "src", name), "utf8");
const labCase = new Function("number", src("lab_case.js") + "\nreturn labCase;")(String), labModel = new Function(src("lab_model.js") + "\nreturn labModel;")();
const text = "Dette er unntatt:\na. en\nb. to\nDepartementet kan gi forskrift.", { ledd } = labModel.split(text, 2);
const tried = change => { const rows = labCase.rowsWith(ledd, change); return rows && labModel.changeOf(ledd, rows).text; };
console.log(JSON.stringify({ ledd: tried({ as: "ledd", after: null, words: "Nytt." }), line: tried({ as: "line", after: "b. to", words: "c. tre" }), gone: tried({ as: "line", after: "b. fire", words: "c. tre" }),
  summary: labCase.summary([{ role: "change" }, { role: "opens" }, { role: "keep" }, { role: "keep" }]), over: [labCase.over("2027-03-16", "2027-03-16"), labCase.over("2027-03-16", "2027-03-17"), labCase.over(null, "2027-03-17")] }));
