import pytest

from matcher.taxonomy.normalizer import extract_skills, load_taxonomy

ALIAS_CASES = [
    (alias, skill)
    for skill, alias_list in load_taxonomy().items()
    for alias in alias_list
]


def get_skills(text):
    return extract_skills(text)["canonical_skills"]


def get_aliases(text):
    return extract_skills(text)["matched_aliases"]


# ---------- taxonomy and output shape ----------

def test_taxonomy_is_large_enough():
    taxonomy = load_taxonomy()
    assert len(taxonomy) >= 60
    assert sum(len(v) for v in taxonomy.values()) >= 80


def test_result_has_expected_keys():
    result = extract_skills("Python")
    assert set(result) == {"canonical_skills", "matched_aliases"}


def test_empty_text():
    assert extract_skills("") == {"canonical_skills": [], "matched_aliases": []}


def test_whitespace_only_text():
    assert extract_skills("   \n\t ") == {"canonical_skills": [], "matched_aliases": []}


# ---------- false-positive traps ----------

def test_go_not_matched_inside_google_or_good():
    assert get_skills("Google Sheets and good leadership") == []


def test_r_not_matched_inside_react_or_words():
    text = "React developer with great research skills"
    assert get_skills(text) == ["react"]
    assert get_aliases(text) == ["react"]


def test_ai_not_matched_inside_words():
    assert get_skills("Maintain the email list") == []


def test_py_not_matched_inside_words():
    assert get_skills("A happy spy") == []


def test_github_does_not_also_give_git():
    assert get_skills("Portfolio on GitHub") == ["github"]


# ---------- real skills that must match ----------

def test_standalone_go_matches():
    assert get_skills("Backend services in Go") == ["go"]


def test_standalone_r_matches():
    assert get_skills("Skills: R, Python") == ["python", "r"]


def test_golang_and_python3():
    text = "Experienced in Golang and Python3"
    assert get_skills(text) == ["go", "python"]
    assert get_aliases(text) == ["golang", "python3"]


def test_cpp_and_csharp_punctuation():
    text = "C++ and C# developer"
    assert get_skills(text) == ["cpp", "csharp"]
    assert get_aliases(text) == ["c#", "c++"]


def test_dotnet_variants():
    text = "Built APIs with .NET and ASP.NET"
    assert get_skills(text) == ["dotnet"]
    assert get_aliases(text) == [".net", "asp.net"]


def test_nodejs_spelling_variants():
    text = "NodeJS, node.js and Node JS"
    assert get_skills(text) == ["nodejs"]
    assert get_aliases(text) == ["node js", "node.js", "nodejs"]


def test_vue_variants():
    text = "Vue 3, Vue.js and Vue3"
    assert get_skills(text) == ["vue"]
    assert get_aliases(text) == ["vue 3", "vue.js", "vue3"]


def test_sklearn_variants():
    text = "sklearn, scikit-learn and scikit learn"
    assert get_skills(text) == ["scikit-learn"]
    assert get_aliases(text) == ["scikit learn", "scikit-learn", "sklearn"]


# ---------- punctuation, case, duplicates, messy text ----------

def test_sentence_ending_full_stop():
    assert get_skills("I know Python.") == ["python"]


def test_slash_comma_semicolon_separators():
    text = "Skills: Python/SQL/Docker; Git, AWS"
    assert get_skills(text) == ["aws", "docker", "git", "python", "sql"]


def test_case_insensitive():
    assert get_skills("PyTorch and TENSORFLOW") == ["pytorch", "tensorflow"]


def test_duplicates_counted_once():
    text = "Python, python, PYTHON"
    assert get_skills(text) == ["python"]
    assert get_aliases(text) == ["python"]


def test_output_is_sorted_and_unique():
    assert get_skills("Zzz Python Docker AWS Python") == ["aws", "docker", "python"]


def test_multiword_skill_across_newline():
    assert get_skills("machine\nlearning") == ["machine-learning"]


# ---------- every alias in the taxonomy works ----------

@pytest.mark.parametrize("alias,skill", ALIAS_CASES)
def test_every_alias_maps_to_its_skill(alias, skill):
    assert skill in get_skills(f"Experience with {alias} projects")
    