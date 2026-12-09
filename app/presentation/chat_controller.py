from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.application.chat_service import ChatService, ChatUnavailableError
from app.domain.request import ChatRequest


def create_chat_controller(chat_service: ChatService) -> Blueprint:
    controller = Blueprint("chat_controller", __name__)

    @controller.post("/api/v1/chat")
    def post_chat():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="El cuerpo debe ser un objeto JSON"), 400
        try:
            incoming = ChatRequest.model_validate(payload)
        except ValidationError as exc:
            fields = {error["loc"][-1] for error in exc.errors() if error["loc"]}
            if "prompt" in fields:
                return jsonify(error="El prompt es obligatorio"), 400
            return jsonify(error="El cuerpo del chat no es válido"), 400

        try:
            reply = chat_service.send(incoming.prompt, incoming.session_id)
        except ChatUnavailableError as exc:
            return jsonify(error=str(exc)), 503
        return jsonify(reply.model_dump(by_alias=True))

    return controller
