@echo off
start "" pyw -3 "%~dp0solr_mapper.pyw" || start "" pythonw "%~dp0solr_mapper.pyw"
