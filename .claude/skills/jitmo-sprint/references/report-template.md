# Report template

Keep it short and in plain words. Numbers beat adjectives. The lead reads many of these.

```
STORY: S<sprint>.<n> <title>
RESULT: done / ready (waiting for merge) / dropped, in one line, with the branch and last commit.

NUMBERS (end-to-end set, same command before and after):
  right            <before> -> <after> of <n>
  wrong ran        <before> -> <after>   (silent: <before> -> <after>)
  needless Q       <before> -> <after>
  per use case     only the ones that moved
  regression sets  heldout / vision / audit / messy_typo: wrong ran <b> -> <a> each

NEW WRONG ACTIONS: none / list each request and what ran
DONE CHECKS: tests <n passed>, fmt+clippy, CI <link or "not yet pushed">, docs updated: <which>
WHAT I CHANGED: 3 bullets at most, files named
WHAT I COULD NOT VERIFY: be plain (not run on the owner's laptop, one seed, noise of +-2)
FOLLOW-UPS: at most 3, one line each, with the reason (do not start them)
NOTES: path of any long write-up in the shared notes folder
```

If the gate failed, say so first, then why, then what you would try. Do not hide a regression
inside a total that went up.
