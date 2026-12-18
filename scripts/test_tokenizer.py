from backend.preprocessing.tokenizer import (
    BGEM3Tokenizer
)


def main():

    tokenizer = BGEM3Tokenizer()

    examples = [

        "MaintiDoc",

        "Architecture du système SAN",

        "SAN-LAB-2000",

        "Maintenance préventive et corrective",

        "Storage Area Network"
    ]

    for text in examples:

        token_ids = tokenizer.encode(text)

        print("-" * 50)

        print("Texte :", text)

        print("Mots :", len(text.split()))

        print("Tokens :", tokenizer.count_tokens(text))

        print("Token IDs :", token_ids)

        print(
            "Decodage :",
            tokenizer.decode(token_ids)
        )

    print("\n[OK] Tokenizer operationnel")


if __name__ == "__main__":

    main()