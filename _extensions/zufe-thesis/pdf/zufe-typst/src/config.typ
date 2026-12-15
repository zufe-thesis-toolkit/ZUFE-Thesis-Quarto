#let defaults = (
  title: "", title-en: "", abstract-title: "", author: "",
  degree: "bachelor", report-style: 0, review-form: "append", anonymous: false, provenance: true,
  toc: true, toc-depth: 3, nocite: (),
  subtitle: "", subtitle-en: "",
  department: "", major: "", student-id: "", supervisor: "", class: "",
  date: none, date-cn: "", date-en: "", keywords-cn: (), keywords-en: (),
)

#let parse-date(value) = {
  if not value.contains(regex("^[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}$")) { return none }
  let (year, month, day) = value.split("-").map(int)
  if month < 1 or month > 12 or day < 1 or day > 31 { return none }
  // 从月初计日，闰年及大小月由 datetime 处理，越月即为无效日期。
  let date = datetime(year: year, month: month, day: 1) + duration(days: day - 1)
  if date.month() == month { date }
}

#let configure(info) = {
  assert(type(info) == dictionary, message: "ZUFE: info must be a dictionary")
  for key in ("degree", "report-style", "review-form", "anonymous", "provenance", "toc", "toc-depth") {
    if key in sys.inputs {
      let value = sys.inputs.at(key)
      if type(defaults.at(key)) == bool {
        assert(value in ("true", "false"), message: "ZUFE: " + key + " must be true or false")
        info.insert(key, value == "true")
      } else if type(defaults.at(key)) == int { info.insert(key, int(value)) }
      else { info.insert(key, value) }
    }
  }
  for key in info.keys() {
    assert(key in defaults, message: "ZUFE: unknown option: " + key)
  }
  let config = defaults + info
  for key in ("anonymous", "provenance", "toc") {
    assert(type(config.at(key)) == bool, message: "ZUFE: " + key + " must be true or false")
  }
  for key in ("keywords-cn", "keywords-en", "nocite") {
    let terms = config.at(key)
    if type(terms) == str { terms = (terms,) }
    assert(type(terms) == array and terms.all(x => type(x) == str),
      message: "ZUFE: " + key + " must be text or an array of strings")
    config.insert(key, terms.map(x => x.trim()).filter(x => x != ""))
  }
  assert(type(config.toc-depth) == int and config.toc-depth >= 1 and config.toc-depth <= 9,
    message: "ZUFE: toc-depth must be an integer from 1 to 9")
  assert(type(config.student-id) == str, message: "ZUFE: 请给 student-id 加引号，以保留学号前导零")
  for key in defaults.keys().filter(k => type(defaults.at(k)) == str) {
    assert(type(config.at(key)) == str, message: "ZUFE: " + key + " must be text")
    config.insert(key, config.at(key).trim())
  }
  assert(config.title != "", message: "ZUFE: title is required")
  assert(config.degree in ("bachelor", "master", "doctor"), message: "ZUFE: degree must be bachelor, master, or doctor")
  assert(type(config.report-style) == int and config.report-style in (0, 1, 2), message: "ZUFE: report-style must be 0, 1, or 2")
  assert(config.review-form in ("append", "separate", "none"), message: "ZUFE: review-form must be append, separate, or none")
  if config.subtitle == "" { config.subtitle-en = "" }
  let date = config.date
  if type(date) == str {
    let value = date.trim()
    date = parse-date(value)
    assert(value == "" or date != none or config.date-cn != "",
      message: "ZUFE: date must be YYYY-MM-DD; use date-cn for literal wording")
  }
  if date != none {
    assert(type(date) == datetime and date.year() != none, message: "ZUFE: date must include a calendar date")
    if config.date-cn == "" { config.date-cn = date.display("[year]年[month repr:numerical padding:none]月") }
    if config.date-en == "" { config.date-en = date.display("[month repr:long] [year]") }
  }
  if config.abstract-title == "" { config.abstract-title = config.title }
  if config.anonymous { config.provenance = false }
  config + (
    school: if config.anonymous { "XX大学" } else { "浙江财经大学" },
    school-en: if config.anonymous { "XX UNIVERSITY" } else { "ZHEJIANG UNIVERSITY OF FINANCE AND ECONOMICS" },
    school-code: if config.anonymous { "XXXXX" } else { "11482" },
    degree-name: (bachelor: "本科", master: "硕士", doctor: "博士").at(config.degree),
    degree-en: if config.degree == "doctor" { "DOCTORAL THESIS" } else { "MASTER  THESIS" },
    include-statement: config.degree != "bachelor" or config.report-style == 0,
    include-acknowledgements: not config.anonymous and (config.degree != "bachelor" or config.report-style == 0),
    include-backcover: config.degree != "bachelor" and not config.anonymous,
  )
}
