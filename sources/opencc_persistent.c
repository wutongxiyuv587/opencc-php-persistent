/* Process-local OpenCC reuse. Linux NTS; based on opencc4php API. */
#include "php.h"
#include "ext/standard/info.h"
#include <opencc.h>
#include <stdlib.h>
#include <string.h>
#ifdef ZTS
#error This isolated experiment supports NTS PHP only
#endif

typedef struct cached_converter {
    char *config;
    char *context;
    opencc_t converter;
    struct cached_converter *next;
} cached_converter;
/* Keep uncommon dynamic configurations request-local after this bound. */
#define OPENCC_CACHE_LIMIT 16
typedef struct { opencc_t converter; int owns_converter; } request_handle;
static cached_converter *converters = NULL;
static unsigned int cached_count = 0;
static zend_long opens = 0, hits = 0;
static int resource_type;

static void release_request_handle(zend_resource *resource) {
    request_handle *handle = resource->ptr;
    if (handle->owns_converter) opencc_close(handle->converter);
    efree(handle);
}
ZEND_BEGIN_ARG_INFO_EX(arg_open, 0, 0, 1)
    ZEND_ARG_TYPE_INFO(0, config, IS_STRING, 0)
ZEND_END_ARG_INFO()
ZEND_BEGIN_ARG_INFO_EX(arg_close, 0, 0, 1)
    ZEND_ARG_INFO(0, converter)
ZEND_END_ARG_INFO()
ZEND_BEGIN_ARG_INFO_EX(arg_convert, 0, 0, 2)
    ZEND_ARG_TYPE_INFO(0, text, IS_STRING, 0)
    ZEND_ARG_INFO(0, converter)
ZEND_END_ARG_INFO()
ZEND_BEGIN_ARG_INFO_EX(arg_none, 0, 0, 0)
ZEND_END_ARG_INFO()

PHP_FUNCTION(opencc_open) {
    zend_string *config;
    if (zend_parse_parameters(ZEND_NUM_ARGS(), "S", &config) == FAILURE) return;
    /* Relative config names are resolved by OpenCC from the current directory.
     * FPM workers can serve different directories, so preserve that context. */
    char cwd[MAXPATHLEN];
    const char *context = "";
    int cacheable = 1;
    if (ZSTR_VAL(config)[0] != '/') {
        if (VCWD_GETCWD(cwd, sizeof(cwd))) context = cwd;
        else cacheable = 0;
    }
    cached_converter *entry = converters;
    while (entry && (strcmp(entry->config, ZSTR_VAL(config)) || strcmp(entry->context, context))) entry = entry->next;
    if (!entry && (!cacheable || cached_count >= OPENCC_CACHE_LIMIT)) {
        opencc_t converter = opencc_open(ZSTR_VAL(config));
        if (converter == (opencc_t)-1) RETURN_FALSE;
        request_handle *handle = emalloc(sizeof(*handle));
        handle->converter = converter;
        handle->owns_converter = 1;
        RETURN_RES(zend_register_resource(handle, resource_type));
    }
    if (!entry) {
        opencc_t converter = opencc_open(ZSTR_VAL(config));
        if (converter == (opencc_t)-1) RETURN_FALSE;
        entry = malloc(sizeof(*entry));
        if (!entry) { opencc_close(converter); RETURN_FALSE; }
        entry->config = strdup(ZSTR_VAL(config));
        if (!entry->config) { free(entry); opencc_close(converter); RETURN_FALSE; }
        entry->context = strdup(context);
        if (!entry->context) { free(entry->config); free(entry); opencc_close(converter); RETURN_FALSE; }
        entry->converter = converter;
        entry->next = converters;
        converters = entry;
        ++cached_count;
        ++opens;
    } else { ++hits; }
    request_handle *handle = emalloc(sizeof(*handle));
    handle->converter = entry->converter;
    handle->owns_converter = 0;
    RETURN_RES(zend_register_resource(handle, resource_type));
}
PHP_FUNCTION(opencc_close) {
    zval *value;
    if (zend_parse_parameters(ZEND_NUM_ARGS(), "r", &value) == FAILURE) return;
    if (!zend_fetch_resource(Z_RES_P(value), "OpenCC", resource_type)) RETURN_FALSE;
    zend_list_close(Z_RES_P(value));
    RETURN_TRUE;
}
PHP_FUNCTION(opencc_convert) {
    zend_string *text; zval *value;
    if (zend_parse_parameters(ZEND_NUM_ARGS(), "Sr", &text, &value) == FAILURE) return;
    request_handle *handle = zend_fetch_resource(Z_RES_P(value), "OpenCC", resource_type);
    if (!handle) RETURN_FALSE;
    char *output = opencc_convert_utf8(handle->converter, ZSTR_VAL(text), -1);
    if (!output) RETURN_FALSE;
    RETVAL_STRING(output);
    opencc_convert_utf8_free(output);
}
PHP_FUNCTION(opencc_error) {
    if (zend_parse_parameters_none() == FAILURE) return;
    const char *error = opencc_error();
    RETURN_STRING(error ? error : "");
}
#ifdef OPENCC_DIAGNOSTICS
PHP_FUNCTION(opencc_experiment_stats) {
    array_init(return_value);
    add_assoc_long(return_value, "native_opens", opens);
    add_assoc_long(return_value, "cache_hits", hits);
    add_assoc_long(return_value, "cached_converters", cached_count);
}
#endif
PHP_MINIT_FUNCTION(opencc) {
    resource_type = zend_register_list_destructors_ex(release_request_handle, NULL, "OpenCC", module_number);
    return SUCCESS;
}
PHP_MSHUTDOWN_FUNCTION(opencc) {
    while (converters) {
        cached_converter *entry = converters;
        converters = entry->next;
        opencc_close(entry->converter);
        free(entry->config); free(entry->context); free(entry);
    }
    cached_count = 0;
    return SUCCESS;
}
PHP_MINFO_FUNCTION(opencc) {
    php_info_print_table_start();
    php_info_print_table_row(2, "opencc support", "enabled");
    php_info_print_table_row(2, "converter lifecycle", "process-local reuse, NTS only");
    php_info_print_table_end();
}
static const zend_function_entry functions[] = {
    PHP_FE(opencc_open, arg_open)
    PHP_FE(opencc_close, arg_close)
    PHP_FE(opencc_convert, arg_convert)
    PHP_FE(opencc_error, arg_none)

#ifdef OPENCC_DIAGNOSTICS
    PHP_FE(opencc_experiment_stats, arg_none)
#endif
    PHP_FE_END
};
zend_module_entry opencc_module_entry = {
    STANDARD_MODULE_HEADER, "opencc", functions,
    PHP_MINIT(opencc), PHP_MSHUTDOWN(opencc), NULL, NULL, PHP_MINFO(opencc),
    "1.0.0-persistent", STANDARD_MODULE_PROPERTIES
};
ZEND_GET_MODULE(opencc)
