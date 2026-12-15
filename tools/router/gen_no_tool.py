"""Write training/router_no_tool.jsonl: requests no tool fits (OUT), and a few plain fact
questions (web.fact) so the line between the two is taught. Written fresh: no test corpus is
read, and train_tool_encoder.py drops any row equal to a held-out request.

    python -I tools/router/gen_no_tool.py > training/router_no_tool.jsonl
"""
import json
import random

rng = random.Random(7)

# Each group: sentence shapes, and what fills them. Nothing a skill does belongs here: no mail,
# calendar, files, messages, music, reminders, weather or calculations.
OUT = [
    (["write a {x}", "can you write me a {x}", "draft a {x} for me", "i need a {x}", "help me write a {x}",
      "compose a {x}", "give me a {x}"],
     ["haiku", "short story", "resignation letter", "leave application", "blog post", "book review",
      "wedding toast", "rap verse", "product description", "linkedin bio", "film script",
      "thank you note", "lab report", "debate speech", "slogan for a bakery", "limerick",
      "complaint letter", "scholarship essay", "travel article", "love letter"]),
    (["explain {x}", "can you explain {x} to me", "help me understand {x}", "walk me through {x}",
      "teach me {x}", "i don't understand {x}, explain it", "{x} in simple terms please"],
     ["quantum physics", "the stock market", "how engines work", "blockchain", "the theory of relativity",
      "mitosis", "supply and demand", "sorting algorithms", "the causes of world war one", "plate tectonics",
      "machine learning", "double entry bookkeeping", "the offside rule", "newton's laws",
      "object oriented programming", "how the internet works", "osmosis", "inflation"]),
    (["{x}"],
     ["why is the sea salty", "why do cats purr", "how does a fridge stay cold", "why do we dream",
      "what causes thunder to be so loud", "why is my program so slow", "why won't my loop end",
      "is pineapple on pizza okay", "which phone is better for gaming",
      "should i learn java or python", "is it worth doing an mba", "what do you think about ai",
      "am i working too much", "what should i wear to an interview", "what should we do this weekend",
      "what is a good name for my puppy", "how do i make friends in a new city",
      "how do i fix a leaking tap", "how do i tie a tie", "how do i make masala chai",
      "how can i get better at public speaking", "how can i save more money", "how do i deal with a rude boss",
      "how to lose weight", "how to prepare for placements", "how to negotiate a salary",
      "how do i remove a stain from my shirt", "what exercises help with back pain"]),
    (["suggest {x}", "recommend {x}", "give me some ideas for {x}", "help me choose {x}", "i need ideas for {x}",
      "what are some good {x}"],
     ["a movie for tonight", "books on history", "a name for my startup", "a birthday surprise",
      "a college project topic", "a healthy breakfast", "a hobby", "places to visit in rajasthan",
      "a workout routine", "a topic for my presentation", "party games", "a diet plan", "a phone under my budget"]),
    (["quiz me on {x}", "test my knowledge of {x}", "ask me questions about {x}", "make flashcards for {x}",
      "make revision notes on {x}", "give me practice problems on {x}", "help me study {x}"],
     ["world capitals", "organic chemistry", "the french language", "indian history", "thermodynamics",
      "data structures", "trigonometry", "the human heart", "economics", "civics", "grammar", "geography"]),
    (["how do you say {x}", "translate {x}", "what is {x}"],
     ["i am hungry in spanish", "see you soon in german", "this paragraph into hindi", "my name in korean",
      "good night in italian", "where is the station in french", "this sentence into marathi"]),
    (["{x}", "please {x}", "can you {x}", "hey {x} for me"],
     ["print the document", "scan this page", "set my wallpaper", "increase the screen brightness",
      "uninstall this game", "install chrome", "clean up my disk", "update windows", "restart the computer",
      "reduce the font size", "connect to the printer", "record my screen", "rename my computer",
      "change my password", "book a movie ticket", "recharge my phone", "order dinner", "transfer money to my friend",
      "buy this for me", "call a plumber", "turn on the air conditioner", "switch off the fan",
      "start the washing machine", "apply for this job", "file my taxes", "renew my passport",
      "fix my wifi router", "check my cibil score", "check my account balance", "track my parcel",
      "check the train status", "check the cricket score", "show me the gold price"]),
    (["{x}"],
     ["improve the wording of this paragraph", "make this sound friendlier", "fix the grammar in my answer",
      "shorten this text", "proofread my assignment", "debug this function", "review my code",
      "turn these points into a paragraph", "solve my physics homework", "do my assignment for me",
      "how are you doing today", "who made you", "are you a real person", "can we just chat",
      "sing something for me", "say something funny", "give me some motivation", "i feel lonely",
      "i had a bad day", "wish me luck", "you are not very helpful", "never mind that"]),
    # Hinglish and texting forms.
    (["{x}", "yaar {x}", "bhai {x}", "{x} na", "please {x}"],
     ["ek joke sunao", "kuch likh do", "ek nibandh likh do", "ye samjha do", "mujhe padha do",
      "koi film suggest karo", "kya pehnu aaj", "khana kya banau", "mujhe neend nahi aa rahi",
      "ticket book kar do", "recharge kar do", "paise bhej do account mein", "printer se print nikal do",
      "mujhe english sikhao", "koi idea do", "tum kaun ho", "mera mood kharab hai"]),
]

# Plain facts, the kind an encyclopedia answers.
FACT = [
    (["who is the {x}", "who's the {x}"],
     ["president of brazil", "prime minister of canada", "author of dune", "founder of tesla",
      "inventor of the radio", "captain of the indian hockey team", "king of spain", "director of jaws"]),
    (["what is the capital of {x}", "capital city of {x}", "what's the population of {x}",
      "what is the national animal of {x}", "what language do they speak in {x}"],
     ["kenya", "peru", "finland", "vietnam", "nepal", "chile", "morocco", "portugal", "mongolia", "iceland"]),
    (["when was {x}", "what year was {x}"],
     ["the colosseum built", "the telephone invented", "india's constitution adopted",
      "the first moon landing", "google founded", "the titanic built"]),
    (["how {x}"],
     ["tall is the burj khalifa", "old is the universe", "deep is the mariana trench",
      "heavy is a blue whale", "many planets are there", "long is the great wall of china",
      "far is mars", "fast is the speed of sound"]),
    (["{x}"],
     ["who wrote the odyssey", "who composed the national anthem of india", "where is machu picchu",
      "what is the boiling point of nitrogen", "what is the chemical symbol for gold",
      "which country has the most islands", "who won the nobel peace prize first",
      "what is the smallest country in the world", "who built the pyramids", "what does dna stand for"]),
]


def rows(groups, label, per_group):
    out = []
    for shapes, fills in groups:
        every = [s.format(x=f) for s in shapes for f in fills]
        # Each filler at least once, then more combinations up to the group's share.
        first = [rng.choice(shapes).format(x=f) for f in fills]
        rest = [t for t in every if t not in first]
        rng.shuffle(rest)
        out += first + rest[: max(0, per_group - len(first))]
    return [(t, label) for t in dict.fromkeys(out)]


for text, label in rows(OUT, "OUT", 110) + rows(FACT, "web.fact", 40):
    print(json.dumps({"text": text, "labels": [label]}))
