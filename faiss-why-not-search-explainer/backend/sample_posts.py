"""
A small sample corpus in the spirit of the 20 Newsgroups dataset used in the
IBM "Semantic Similarity with FAISS" lab. The posts are original short texts so
the app runs offline (sklearn's fetch_20newsgroups needs a download).

Some posts deliberately avoid the obvious keywords (e.g. a car post that never
says "car"), so you can watch keyword-style retrieval miss them and use the
Why-Not panel to see why.
"""

from typing import TypedDict


class Doc(TypedDict):
    id: int
    topic: str
    text: str


_RAW: list[tuple[str, str]] = [
    # --- sci.space ---
    ("sci.space", "The shuttle launch was scrubbed again because of high winds over the pad. NASA says the next window opens Thursday morning."),
    ("sci.space", "Does anyone know how much delta-v you need to get from low Earth orbit to a lunar transfer trajectory?"),
    ("sci.space", "Watched the rocket booster land itself on the drone ship last night. Reusable first stages are changing the cost of getting to orbit."),
    ("sci.space", "The probe sent back pictures of Jupiter's moon Europa. Scientists think there is a liquid ocean under the ice."),
    ("sci.space", "Astronauts on the station spent six hours outside fixing a cooling pump. Spacewalks are still the riskiest part of the job."),
    ("sci.space", "How do telescopes in orbit stay pointed so precisely? I read they use reaction wheels and gyroscopes."),
    ("sci.space", "Getting off the planet is the expensive part; once you're up there, moving between destinations is comparatively cheap."),
    ("sci.space", "Mars rovers move slowly because each command takes up to twenty minutes to arrive from Earth."),
    # --- rec.autos ---
    ("rec.autos", "My car makes a grinding noise when I brake. Is it time to replace the pads or the rotors?"),
    ("rec.autos", "Thinking of trading my sedan for a hybrid. Has anyone measured real-world fuel economy in winter?"),
    ("rec.autos", "Changed the oil and filter myself this weekend. Saved forty dollars and only spilled a little."),
    ("rec.autos", "The check engine light came on after I filled up. Turned out the gas cap wasn't tightened."),
    ("rec.autos", "Every time I hit the pedal hard on the highway there's a metal-on-metal screech from the front wheels."),
    ("rec.autos", "Electric vehicles have far fewer moving parts, so maintenance is mostly tires and wiper fluid."),
    ("rec.autos", "Is it worth paying for synthetic oil in an older engine with high mileage?"),
    ("rec.autos", "My pickup's transmission slips between second and third gear when it's cold outside."),
    # --- sci.med ---
    ("sci.med", "My doctor says my blood pressure is borderline high and suggested less salt and more walking."),
    ("sci.med", "Can someone explain how vaccines train the immune system to recognize a virus?"),
    ("sci.med", "I've had a pounding headache behind my eyes for three days and painkillers barely help."),
    ("sci.med", "Antibiotics don't work on colds because colds are caused by viruses, not bacteria."),
    ("sci.med", "Getting seven to nine hours of sleep improves memory and lowers the risk of heart disease."),
    ("sci.med", "My head has been throbbing every afternoon since I started the new job; could it be screen time?"),
    ("sci.med", "Type 2 diabetes can often be managed with diet, exercise and medication like metformin."),
    ("sci.med", "The pharmacist warned me not to mix this medicine with grapefruit juice."),
    # --- comp.graphics ---
    ("comp.graphics", "What's the fastest way to rotate a 3D model? I'm using quaternions to avoid gimbal lock."),
    ("comp.graphics", "Ray tracing finally runs in real time on consumer GPUs thanks to dedicated hardware."),
    ("comp.graphics", "How do I convert a PNG with transparency to a JPEG without the background turning black?"),
    ("comp.graphics", "Shaders are small programs that run on the graphics card for every pixel or vertex."),
    ("comp.graphics", "Anti-aliasing smooths the jagged edges you see on diagonal lines in rendered images."),
    ("comp.graphics", "My image editor makes photos look washed out after export; I think it's a color profile issue."),
    ("comp.graphics", "Texture mapping wraps a 2D picture around a 3D surface so a sphere can look like a planet."),
    ("comp.graphics", "Bezier curves are defined by control points and are used for fonts and vector drawings."),
    # --- rec.sport.baseball ---
    ("rec.sport.baseball", "The pitcher threw a no-hitter through eight innings before giving up a double in the ninth."),
    ("rec.sport.baseball", "Is the designated hitter rule good for the game or does it take away strategy?"),
    ("rec.sport.baseball", "Our shortstop leads the league in errors but he's hitting over .300 so they keep him."),
    ("rec.sport.baseball", "Spring training starts next month; can't wait to see the new rookies in the outfield."),
    ("rec.sport.baseball", "The closer blew another save last night. The bullpen has been terrible all season."),
    ("rec.sport.baseball", "Home runs are up this year and some players blame a livelier ball."),
    ("rec.sport.baseball", "Stealing second base takes speed, but reading the pitcher's move matters more."),
    ("rec.sport.baseball", "The team traded two prospects for a veteran starter before the deadline."),
    # --- sci.crypt ---
    ("sci.crypt", "Public key encryption lets two people agree on a secret without ever meeting."),
    ("sci.crypt", "Never roll your own crypto; use a well-reviewed library for encryption."),
    ("sci.crypt", "How long would it take to brute force a 128-bit key with today's hardware?"),
    ("sci.crypt", "Password hashes should use a slow function like bcrypt or Argon2 with a unique salt."),
    ("sci.crypt", "The government wants a backdoor in phones, but any key that opens one lock can be stolen."),
    ("sci.crypt", "Quantum computers could break RSA, which is why people are researching post-quantum schemes."),
    ("sci.crypt", "Scrambling a message so only the intended reader can unscramble it is older than computers."),
    ("sci.crypt", "Two-factor authentication stops most account takeovers even when a password leaks."),
]

DOCS: list[Doc] = [{"id": i, "topic": t, "text": x} for i, (t, x) in enumerate(_RAW)]
