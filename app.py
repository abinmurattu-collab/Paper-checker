"""Paper Checker: text overlap and writing-style review. Runs on your own computer."""
import re
import statistics

import streamlit as st
from docx import Document
from pypdf import PdfReader

STOCK_PHRASES = [
    "delve into", "it is important to note", "in today's world", "plays a crucial role",
    "in the realm of", "a testament to", "furthermore", "moreover", "in conclusion",
    "rapidly evolving", "multifaceted", "paramount",
]


def read_file(file):
    name = file.name.lower()
    if name.endswith(".pdf"):
        return "\n".join(page.extract_text() or "" for page in PdfReader(file).pages)
    if name.endswith(".docx"):
        return "\n".join(p.text for p in Document(file).paragraphs)
    return file.read().decode("utf-8", errors="ignore")


def sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s]


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower())


def ngrams(tokens, n=5):
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def find_overlap(paper, sources):
    """sources: {name: text}. Returns sentences sharing 5-word runs with a source."""
    index = {name: ngrams(words(text)) for name, text in sources.items()}
    results = []
    for sentence in sentences(paper):
        grams = ngrams(words(sentence))
        if not grams:
            continue
        name, score = max(
            ((n, len(grams & g) / len(grams)) for n, g in index.items()),
            key=lambda item: item[1], default=(None, 0),
        )
        if score >= 0.3:
            results.append((sentence, name, score))
    return results


def style_review(paper):
    sents = sentences(paper)
    lengths = [len(words(s)) for s in sents]
    notes = []
    if len(lengths) >= 5:
        mean = statistics.mean(lengths)
        if mean and statistics.pstdev(lengths) / mean < 0.3:
            notes.append("Sentence lengths are very similar. Vary them where it helps the reader.")
    lower = paper.lower()
    for phrase in STOCK_PHRASES:
        count = len(re.findall(r"\b" + re.escape(phrase) + r"\b", lower))
        if count:
            notes.append(f"Stock phrase '{phrase}' used {count} time(s). Say the specific point instead.")
    for s in sents:
        if len(words(s)) > 40:
            notes.append(f"Long sentence, consider splitting: {s[:100]}...")
    return notes


def main():
    st.title("Paper Checker")
    st.caption("Checks overlap only against the sources you add. It does not search the internet. "
               "Style notes cannot tell whether a person or an AI wrote the text.")

    paper_file = st.file_uploader("Your paper", type=["pdf", "docx", "txt"])
    source_files = st.file_uploader("Source papers you read or cited",
                                    type=["pdf", "docx", "txt"], accept_multiple_files=True)

    if not st.button("Check") or not paper_file:
        return

    paper = read_file(paper_file)
    if not words(paper):
        st.error("No text found. Scanned PDFs are not supported.")
        return

    st.header("1. Text overlap")
    if not source_files:
        st.warning("Add source papers to check overlap.")
    else:
        matches = find_overlap(paper, {f.name: read_file(f) for f in source_files})
        share = len(matches) / len(sentences(paper))
        st.metric("Sentences with matching wording", f"{share:.0%}")
        for sentence, name, score in matches:
            with st.expander(f"{score:.0%} match with {name}: {sentence[:60]}..."):
                st.write(sentence)
                st.info("Fix: quote it exactly and cite it, or close the source, explain the idea "
                        "in your own words, and still cite it.")

    st.header("2. Writing style")
    notes = style_review(paper)
    if not notes:
        st.write("No style issues found by these simple rules.")
    for note in notes:
        st.write("- " + note)


if __name__ == "__main__":
    main()
