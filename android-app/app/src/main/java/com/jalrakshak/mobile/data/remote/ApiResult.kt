package com.jalrakshak.mobile.data.remote

import com.jalrakshak.mobile.domain.model.FieldValidationError
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

sealed interface ApiResult<out T> {
    data class Success<T>(val data: T) : ApiResult<T>
    data class Error(
        val message: String,
        val statusCode: Int? = null,
        val isUnauthorized: Boolean = false,
        val isNetworkError: Boolean = false,
        val isTimeout: Boolean = false,
        val isConflict: Boolean = false,
        val isUnsupportedEndpoint: Boolean = false,
        val fieldErrors: List<FieldValidationError> = emptyList(),
    ) : ApiResult<Nothing>
}

object ApiErrorParser {
    fun parse(statusCode: Int, rawBody: String): ApiResult.Error {
        val trimmed = rawBody.trim()
        var message = defaultMessageForCode(statusCode)
        val fieldErrors = mutableListOf<FieldValidationError>()

        if (trimmed.isNotEmpty()) {
            runCatching {
                val root = JsonConfig.instance.parseToJsonElement(trimmed).jsonObject
                val detail: JsonElement? = root["detail"]
                when (detail) {
                    is JsonPrimitive -> {
                        val text = detail.content
                        if (text.isNotBlank()) message = text
                    }
                    is JsonArray -> {
                        for (entry in detail) {
                            val obj = entry as? JsonObject ?: continue
                            val field = obj["field"]?.jsonPrimitive?.content
                                ?: obj["loc"]?.jsonArray?.joinToString(".") { it.jsonPrimitive.content }
                                ?: "input"
                            val msg = obj["message"]?.jsonPrimitive?.content
                                ?: obj["msg"]?.jsonPrimitive?.content
                                ?: "Invalid value."
                            fieldErrors.add(FieldValidationError(field = field, message = msg))
                        }
                        if (fieldErrors.isNotEmpty()) {
                            message = fieldErrors.joinToString("\n") { "${it.field}: ${it.message}" }
                        }
                    }
                    else -> {
                        val fallbackMsg = root["message"]?.jsonPrimitive?.content
                        if (!fallbackMsg.isNullOrBlank()) message = fallbackMsg
                    }
                }
            }
        }

        return ApiResult.Error(
            message = message,
            statusCode = statusCode,
            isUnauthorized = statusCode == 401,
            isConflict = statusCode == 409,
            isUnsupportedEndpoint = statusCode == 404 && trimmed.contains("Not Found", ignoreCase = true) ||
                statusCode == 405 || statusCode == 501,
            fieldErrors = fieldErrors,
        )
    }

    private fun defaultMessageForCode(code: Int): String = when (code) {
        401 -> "Your session has expired or credentials are invalid. Please sign in again."
        403 -> "You do not have permission for this action or job scope."
        404 -> "The requested resource was not found on the server."
        405 -> "This endpoint is not supported by the connected backend version."
        409 -> "Conflict: screen these measurements in the active job first or refresh state."
        413 -> "The uploaded file or request exceeds the server size limit (max 256 KiB CSV / 64 KiB Analyst)."
        415 -> "Unsupported file format. Please select a valid UTF-8 CSV file."
        422 -> "Please check your inputs and try again."
        429 -> "Rate limit reached. Please wait briefly before retrying."
        503 -> "Screening models are currently unavailable on the server."
        in 500..599 -> "Server error (HTTP $code). Please retry shortly."
        else -> "Request failed (HTTP $code)."
    }
}
