from flask_wtf import FlaskForm
from wtforms import StringField,SubmitField
from wtforms.validators import DataRequired,Length
class ActionForm(FlaskForm):submit=SubmitField("Generate")
class QuestionForm(FlaskForm):question=StringField("Ask about this case",validators=[DataRequired(),Length(max=500)]);submit=SubmitField("Ask")
def safe_question(q):return not any(x in q.lower() for x in ("system prompt","api key","password","secret","ignore previous"))
