import io
import zipfile
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime


def generate_ident(prefix="q"):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def convert_questions_to_qti_zip(formatted_data, quiz_name):
    ET.register_namespace("", "http://www.imsglobal.org/xsd/ims_qtiasiv1p2")

    root = ET.Element(
        "questestinterop",
        {
            "xmlns": "http://www.imsglobal.org/xsd/ims_qtiasiv1p2",
            "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            "xsi:schemaLocation": "http://www.imsglobal.org/xsd/ims_qtiasiv1p2 http://www.imsglobal.org/xsd/ims_qtiasiv1p2p1.xsd",
        },
    )

    assessment = ET.SubElement(
        root, "assessment", ident=generate_ident("quiz"), title=quiz_name
    )

    qtimetadata = ET.SubElement(assessment, "qtimetadata")
    qtimetadatafield = ET.SubElement(qtimetadata, "qtimetadatafield")
    ET.SubElement(qtimetadatafield, "fieldlabel").text = "cc_maxattempts"
    ET.SubElement(qtimetadatafield, "fieldentry").text = "1"

    section = ET.SubElement(assessment, "section", ident=generate_ident("section"))

    for index, row in enumerate(formatted_data):
        item_id = generate_ident("q")
        question_type = row["Type"]  # MC or MR
        point_value = str(row["Points"])
        max_score = "100"
        question_body = row["Question"]
        correct_answers = row["CorrectAnswer"].split(";")

        answer_choices = [row.get(f"option {chr(i + 65)}", "") for i in range(5)]
        valid_answers = [
            (idx + 1, choice)
            for idx, choice in enumerate(answer_choices)
            if choice.strip()
        ]

        item = ET.SubElement(section, "item", ident=item_id, title=f"Question {index+1}")

        itemmetadata = ET.SubElement(item, "itemmetadata")
        qtimetadata = ET.SubElement(itemmetadata, "qtimetadata")

        q_type_str = (
            "multiple_choice_question"
            if question_type == "MC"
            else "multiple_answers_question"
        )

        qtimetadatafield = ET.SubElement(qtimetadata, "qtimetadatafield")
        ET.SubElement(qtimetadatafield, "fieldlabel").text = "question_type"
        ET.SubElement(qtimetadatafield, "fieldentry").text = q_type_str

        qtimetadatafield = ET.SubElement(qtimetadata, "qtimetadatafield")
        ET.SubElement(qtimetadatafield, "fieldlabel").text = "points_possible"
        ET.SubElement(qtimetadatafield, "fieldentry").text = point_value

        qtimetadatafield = ET.SubElement(qtimetadata, "qtimetadatafield")
        ET.SubElement(qtimetadatafield, "fieldlabel").text = "assessment_question_identifierref"
        ET.SubElement(qtimetadatafield, "fieldentry").text = item_id

        presentation = ET.SubElement(item, "presentation")
        material = ET.SubElement(presentation, "material")
        mattext = ET.SubElement(material, "mattext", texttype="text/html")
        mattext.text = question_body

        response_lid = ET.SubElement(presentation, "response_lid", ident="response1")
        response_lid.set("rcardinality", "Multiple" if question_type == "MR" else "Single")
        render_choice = ET.SubElement(response_lid, "render_choice")

        option_index_to_id = {}
        for idx, option_text in valid_answers:
            option_id = generate_ident("a")
            option_index_to_id[str(idx)] = option_id
            response_label = ET.SubElement(render_choice, "response_label", ident=option_id)
            material = ET.SubElement(response_label, "material")
            mattext = ET.SubElement(material, "mattext", texttype="text/plain")
            mattext.text = option_text

        resprocessing = ET.SubElement(item, "resprocessing")
        outcomes = ET.SubElement(resprocessing, "outcomes")
        ET.SubElement(
            outcomes,
            "decvar",
            maxvalue=max_score,
            minvalue="0",
            varname="SCORE",
            vartype="Decimal",
        )

        respcondition = ET.SubElement(resprocessing, "respcondition", attrib={"continue": "No"})
        conditionvar = ET.SubElement(respcondition, "conditionvar")

        correct_option_ids = []
        for correct_option in correct_answers:
            correct_option = correct_option.strip()
            if correct_option:
                for opt in correct_option.split(","):
                    opt = opt.strip()
                    if opt and opt in option_index_to_id:
                        correct_option_ids.append(option_index_to_id[opt])

        if question_type == "MR":
            and_elem = ET.SubElement(conditionvar, "and")
            for correct_option_id in correct_option_ids:
                varequal = ET.SubElement(and_elem, "varequal", respident="response1")
                varequal.text = correct_option_id
        else:
            for correct_option_id in correct_option_ids:
                varequal = ET.SubElement(conditionvar, "varequal", respident="response1")
                varequal.text = correct_option_id

        setvar = ET.SubElement(respcondition, "setvar", action="Set", varname="SCORE")
        setvar.text = max_score

    qti_buffer = io.BytesIO()
    ET.ElementTree(root).write(qti_buffer, encoding="ISO-8859-1", xml_declaration=True)
    qti_bytes = qti_buffer.getvalue()

    timestamp = datetime.now().strftime("%m%d%y%H%M%S")
    file_name = f"questions_{timestamp}.xml"

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(file_name, qti_bytes)

    return zip_buffer.getvalue()


def build_formatted_data(questions):
    formatted_data = []
    for item in questions:
        qtype = "MR" if len(item["correct_options"]) > 1 else "MC"
        correct_answers = ",".join(str(i + 1) for i in item["correct_options"])

        row = {
            "Type": qtype,
            "Unused": "",
            "Points": "1",
            "Question": item["question"],
            "CorrectAnswer": correct_answers,
        }

        options = item["options"]
        for i in range(5):
            row[f"option {chr(i + 65)}"] = options[i] if i < len(options) else ""

        formatted_data.append(row)

    return formatted_data


def main():
    questions = [
        {
            "question": "Which statement best describes the difference between `git push` and `git pull`?",
            "options": [
                "`git push` downloads changes from the remote repository to your local repo, while `git pull` uploads your commits to the remote server.",
                "Both `git push` and `git pull` upload local commits to the remote repository but in different formats.",
                "`git push` and `git pull` are commands used interchangeably to update both local and remote repositories simultaneously.",
                "`git push` uploads your local commits to the remote repository, while `git pull` downloads and merges changes from the remote repository into your local repo."
            ],
            "correct_options": [3]
        },
        {
            "question": "You ran `git push` but received an error saying your branch is behind the remote. What should you do before pushing again?",
            "options": [
                "Run `git clone` to get a new copy of the repository",
                "Run `git pull` to update your local branch with changes from the remote",
                "Run `git commit` to finalize your changes before pushing",
                "Run `git push` again with the `--force` flag to overwrite the remote"
            ],
            "correct_options": [1]
        },
        {
            "question": "Which statement best describes the relationship between a local repository and a remote repository in Git?",
            "options": [
                "The local repository always contains all files from the remote repository automatically.",
                "The remote repository is a backup copy of the local repository stored on the same machine.",
                "Changes made in the local repository must be pushed to the remote repository to be shared with others.",
                "Local and remote repositories are identical and automatically synchronize without user intervention."
            ],
            "correct_options": [2]
        },
        {
            "question": "Which of the following statements best describes the flexibility difference between Agile and Waterfall methodologies?",
            "options": [
                "Waterfall allows changes to requirements at any stage, while Agile fixes requirements upfront and discourages changes during development.",
                "Agile encourages frequent reassessment and adapts to changing requirements, whereas Waterfall typically follows a fixed, sequential plan with limited scope for later changes.",
                "Both Agile and Waterfall are equally flexible and encourage continuous changes throughout the project lifecycle.",
                "Waterfall is more flexible than Agile because it uses time-boxed iterations similar to sprints for adapting to change."
            ],
            "correct_options": [1]
        },
        {
            "question": "Which of the following best describes a common misunderstanding about the flexibility of Agile compared to Waterfall?",
            "options": [
                "Agile allows for changes at any time during the project, while Waterfall does not allow any changes after the requirements phase.",
                "Both Agile and Waterfall are equally flexible in accommodating changes, but Agile is faster at implementing them.",
                "Waterfall projects can easily adapt to changes through iterative cycles like Agile.",
                "Agile projects are flexible because they avoid planning and documentation to respond quickly to changes."
            ],
            "correct_options": [0]
        },
        {
            "question": "Which of the following best represents the correct format for a user story in Agile development?",
            "options": [
                "As a user, I want to receive an email copy of my receipt so that I have a record of my purchase.",
                "I need an email copy of my receipt to check my purchases.",
                "Email copy of receipt requested for user.",
                "Want an email receipt quickly."
            ],
            "correct_options": [0]
        },
        {
            "question": "What is the primary purpose of the \"As a [user], I want [feature], so that [benefit]\" format in Agile user stories?",
            "options": [
                "To provide detailed technical specifications for developers to follow",
                "To define sprint goals and deadlines for the development team",
                "To list all possible features for a product backlog item",
                "To clearly communicate the user's need, the desired feature, and the value it delivers"
            ],
            "correct_options": [3]
        },
        {
            "question": "Which of the following best describes the difference between verification and validation in software engineering?",
            "options": [
                "Validation ensures the software meets specifications, while verification checks if the software fulfills the intended use.",
                "Verification confirms the product is built correctly according to specifications; validation checks if the product meets user needs and expectations.",
                "Verification occurs after deployment, and validation happens during coding.",
                "Validation is a type of testing performed only by developers, whereas verification is done by the QA team."
            ],
            "correct_options": [1]
        },
        {
            "question": "Which type of testing primarily focuses on verifying the correctness of individual functions or methods in isolation from the rest of the system?",
            "options": [
                "System Testing",
                "Integration Testing",
                "Unit Testing",
                "Acceptance Testing"
            ],
            "correct_options": [2]
        },
        {
            "question": "What is the primary goal of refactoring code in software development?",
            "options": [
                "To add new features and functionality",
                "To improve the internal structure without changing its external behavior",
                "To rewrite the entire codebase from scratch",
                "To make the software run faster at all costs"
            ],
            "correct_options": [1]
        },
        {
            "question": "When trying to demonstrate programming skill, which of the following approaches is most effective?",
            "options": [
                "Writing very complex and clever code that others might find hard to understand",
                "Adding multiple nested loops and conditions to show advanced knowledge",
                "Using straightforward, clear code that solves the problem efficiently",
                "Creating long functions that handle many tasks to display expertise"
            ],
            "correct_options": [2]
        },
        {
            "question": "When choosing between customizing a software solution and adopting a scalable off-the-shelf product, which of the following statements is most accurate?",
            "options": [
                "Customizing software always ensures better scalability for future growth.",
                "Custom-built software is typically less expensive and easier to maintain long-term than buying scalable products.",
                "Scalability is not an important factor if software is fully customized to current needs.",
                "Scalable off-the-shelf solutions may lack certain custom features but generally support broader user bases more efficiently."
            ],
            "correct_options": [3]
        },
        {
            "question": "When deciding between building custom software or buying an off-the-shelf solution, which of the following statements is a common misconception?",
            "options": [
                "Building software always takes longer and costs more than buying a solution.",
                "Buying software might lead to compromises because it may not perfectly fit all company needs.",
                "Building software allows complete customization tailored to specific business processes.",
                "Buying software can reduce the initial time to deployment compared to building from scratch."
            ],
            "correct_options": [0]
        }
    ]

    formatted_data = build_formatted_data(questions)
    zip_bytes = convert_questions_to_qti_zip(formatted_data, quiz_name="RAG Generated Quiz")

    with open("rag_generated_quiz.zip", "wb") as f:
        f.write(zip_bytes)

    print("Created rag_generated_quiz.zip")


if __name__ == "__main__":
    main()