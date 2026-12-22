from dataclasses import dataclass


@dataclass(frozen=True)
class Reply:
    en: str
    hi: str | None = None  # Hinglish

    def text(self, lang: str) -> str:
        return self.hi if lang == "hi" and self.hi else self.en


def rupees(n: int) -> str:
    return f"₹{n:,}"


def preview_prompt(preview: dict) -> Reply:
    r = preview["restaurant"]["name"]
    items = ", ".join(f"{i['quantity']}× {i['name']}" for i in preview["items"])
    total = rupees(preview["total"])
    eta = preview["eta_minutes"]
    addr = preview["delivery_address"]["line"]
    return Reply(
        f"Ready to order {items} from {r}: {total}, arriving in about {eta} min at {addr}. "
        "Shall I place it? Reply **yes** to order, or tell me what to change.",
        f"{r} se {items}: {total}, lagbhag {eta} min mein {addr} par. "
        "Order kar doon? **Haan** bolein, ya batayein kya badalna hai.",
    )


def amount_prompt(preview: dict) -> Reply:
    reasons = " and ".join(preview.get("amount_confirmation_reasons") or []).replace("the user's", "your")
    total = rupees(preview["total"])
    return Reply(
        f"Just to double-check: the {reasons}. Please confirm you want to spend {total} — reply **yes, {preview['total']}** "
        "to place it, or tell me what to change.",
        f"Ek baar confirm kar lein: {reasons}. Kya aap {total} kharch karna chahte hain? **Haan, {preview['total']}** "
        "bolein ya batayein kya badalna hai.",
    )
