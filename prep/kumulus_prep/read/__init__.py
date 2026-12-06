"""Reading inbound texts (SPEC P17): what a language model reads from each text, checked by Python.

One reading per text unit: every inbound message with text and every voice-call transcript. A reading
holds the raw text, its SHA-256 and the parameters the text states (glass, injury, drivable, questions,
deadlines, amounts ...), each with a verbatim quote. The parameters and their allowed values are defined
in rules.json ("reading"); the instructions are in prep/claude/reading_prompt.md. Both are the same for
every reader.

Who reads:
  * For the case (B2): Claude read the texts in the chat session and wrote the readings; they are
    committed in prep/claude/message_readings.json. No API call anywhere.
  * Later (B1): ``api.py`` calls a model with the same prompt and writes the same file:
        python -m kumulus_prep.read --db output/kumulus.db --missing-only
    It needs .env (see .env.example). The pipeline, the CI and the app never call a model; they only
    read the file.

Python never trusts a reading blindly: unknown parameters or values, a quote that isn't in the text, or
a text that changed since it was read (hash) make the reading invalid. An inbound text (customer,
workshop, lawyer, assessor) without a valid reading is treated as unread, and an unread text never goes
to the batch or to "no action" (see triage).

Submodules:
    units.py     the texts that can be read, straight from the raw tables
    prompt.py    the prompt: reading_prompt.md plus the parameter list from rules.json
    validate.py  the checks of one reading (values, quotes, hash)
    files.py     load and validate readings files; build the committed file
    api.py       the optional API reader (through kumulus_prep.llm: Anthropic or an OpenAI-compatible endpoint)
    __main__.py  command line: --check, --todo, --from-notes, --dry-run, or read via API
"""

from ..llm import http_post, load_env
from .api import call_model, read_with_api
from .files import READINGS_FILE, SCHEMA, finalize, load_readings
from .prompt import PROMPT_FILE, prompt
from .units import norm, sha256, text_units
from .validate import check_reading

__all__ = ["call_model", "http_post", "load_env", "read_with_api", "READINGS_FILE", "SCHEMA", "finalize",
           "load_readings", "PROMPT_FILE", "prompt", "norm", "sha256", "text_units", "check_reading"]
