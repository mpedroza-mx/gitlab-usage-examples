package org.learning.spring.spring_boot_jpa.controller;

import jakarta.websocket.server.PathParam;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.List;
import java.util.Map;


@RestController
@RequestMapping("/api/vulenabilities")
public class VulnerableController {

    @Autowired
    private JdbcTemplate jdbcTemplate;


    @GetMapping("/query")
    public List<Map<String, Object>> searchUser(@RequestParam String name) {
        String sql = "SELECT * FROM user WHERE name = '" + name + "'";
        return jdbcTemplate.queryForList(sql);
    }

    @GetMapping("/files")
    public String getCountryName(@PathParam("name") String filename) throws IOException {
        File file = new File("/var/www/uploads/" + filename);
        return new String(Files.readAllBytes(file.toPath()));
    }


}
