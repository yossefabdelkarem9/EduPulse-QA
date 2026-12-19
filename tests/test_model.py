"""The early-warning models: no leakage between train and test, sensible quality."""
from src import data, model


def test_models_train_and_predict():
    enr, students = data.enrollments(), data.students()
    dataset = model.build_dataset(enr, students)
    train, test = model.split(dataset)
    assert not set(train.student_id) & set(test.student_id)      # split by student
    risk, gpa = model.train_risk_models(dataset), model.train_gpa_models(dataset)
    assert risk["table"].f1.max() > 0.7 and gpa["table"].R2.max() > 0.5
    sid = students.student_id[0]
    forecast = model.predict_student(risk["model"], gpa["model"],
                                     enr[enr.student_id == sid].to_dict("records"),
                                     students.major[0], 18)
    assert forecast["severity"] in ("Low", "Medium", "High") and 0 <= forecast["next_gpa"] <= 4
